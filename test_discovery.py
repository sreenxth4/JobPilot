import unittest
from discovery import discover, postings

def job(n, title, city, update="2026-01-01"):
    return {"id":n,"title":title,"location":{"name":city},"absolute_url":f"https://example.com/jobs/{n}",
            "updated_at":update,"content":"&lt;p&gt;Python role&lt;/p&gt;"}

class DiscoveryTests(unittest.TestCase):
    def test_location_title_and_dedup(self):
        old = job(1,"Software Engineer","Bengaluru")
        new = job(1,"Junior Software Engineer","Hyderabad","2026-02-01")
        senior = job(2,"Senior Backend Engineer","Hyderabad")
        foreign = job(3,"Python Engineer","London")
        abbreviated = job(5,"Sr. Backend Engineer","Bengaluru")
        distinct = job(4,"Junior Software Engineer","Hyderabad")
        result = postings({"jobs":[old,new,senior,foreign,distinct,abbreviated]}, "example")
        self.assertEqual([r["id"] for r in result],["greenhouse:example:1","greenhouse:example:4"])
        self.assertEqual(result[0]["description"],"Python role")
        self.assertEqual(result[0]["eligibility"],"unverified")

    def test_rejects_bad_board_before_network(self):
        with self.assertRaises(ValueError):
            discover("https://example.com")

    def test_rejects_unsafe_link(self):
        item=job(4,"Software Engineer","Hyderabad")
        item["absolute_url"]="javascript:alert(1)"
        self.assertEqual(postings({"jobs":[item]},"example"),[])
