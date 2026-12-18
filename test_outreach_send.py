import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock,Mock,patch
from integrations.send import build_request,deliver,email_preview
DRAFT={"board":"example","id":10,"recipient":"recruiting@example.com","subject":"Interest in Engineer","body":"Hello, this is a synthetic example."}
def response():
    transport=MagicMock()
    transport.open.return_value.__enter__.return_value.status=201
    return transport
class SendTests(TestCase):
    def test_sandbox_payload_only_one_recipient(self):
        req=build_request(DRAFT,"fake","applicant@example.com",True)
        self.assertEqual(req.get_header("X-sib-sandbox"),"drop")
        self.assertEqual(json.loads(req.data)["to"],[{"email":"recruiting@example.com"}])
    def test_changed_message_requires_fresh_preview(self):
        preview=email_preview(DRAFT)
        fake=response()
        with self.assertRaises(ValueError):
            deliver({**DRAFT,"body":"Changed","mode":"sandbox","confirm":True,"fingerprint":preview["fingerprint"]},opener=fake)
        fake.open.assert_not_called()
    def test_sandbox_accepted_is_not_a_send(self):
        fake=response(); preview=email_preview(DRAFT)
        with patch.dict("os.environ",{"BREVO_API_KEY":"test","BREVO_SENDER_EMAIL":"applicant@example.com"}):
            result=deliver({**DRAFT,"mode":"sandbox","confirm":True,"fingerprint":preview["fingerprint"]},opener=fake)
        self.assertFalse(result["sent"])
        self.assertFalse(result["delivery_confirmed"])
        self.assertEqual(fake.open.call_count,1)
    def test_live_off_and_duplicate_prevention(self):
        fake=response(); preview=email_preview(DRAFT)
        payload={**DRAFT,"mode":"live","confirm":True,"fingerprint":preview["fingerprint"]}
        with patch.dict("os.environ",{"JOBPILOT_LIVE_OUTREACH":"0"}):
            with self.assertRaises(ValueError): deliver(payload,opener=fake)
        with tempfile.TemporaryDirectory() as folder,patch.dict("os.environ",{"JOBPILOT_LIVE_OUTREACH":"1","BREVO_API_KEY":"test","BREVO_SENDER_EMAIL":"applicant@example.com"}):
            db=Path(folder)/"local.sqlite3"
            self.assertTrue(deliver(payload,opener=fake,db=db)["accepted"])
            with self.assertRaises(ValueError): deliver(payload,opener=fake,db=db)
        self.assertEqual(fake.open.call_count,1)

    def test_uncertain_send_does_not_retry(self):
        fake=Mock()
        fake.open.side_effect=TimeoutError()
        payload={**DRAFT,"mode":"live","confirm":True,"fingerprint":email_preview(DRAFT)["fingerprint"]}
        with tempfile.TemporaryDirectory() as folder,patch.dict("os.environ",{"JOBPILOT_LIVE_OUTREACH":"1","BREVO_API_KEY":"test","BREVO_SENDER_EMAIL":"applicant@example.com"}):
            db=Path(folder)/"local.sqlite3"
            with self.assertRaisesRegex(ValueError,"did not confirm"): deliver(payload,opener=fake,db=db)
            with self.assertRaisesRegex(ValueError,"already attempted"): deliver(payload,opener=fake,db=db)
        self.assertEqual(fake.open.call_count,1)
