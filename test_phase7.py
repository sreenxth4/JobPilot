import json
import unittest
from discovery import postings
from test_discovery import job
from serve import review

class Phase7Tests(unittest.TestCase):
    def test_role_locations_and_review_cap(self):
        fixtures={"visible":[["Junior Frontend Developer","Bengaluru"],["Full-Stack Engineer","Hyderabad"],["Fullstack Developer","Remote, India"],["AI Evaluation Engineer","India"],["LLM Evaluation Engineer","Bengaluru"],["Benchmark Engineer","India"],["Software Engineer 1","India"],["Software Engineer I","India"]],"review":[["Graduate Engineer Trainee","Hyderabad"],["Engineering Trainee","Bangalore"]],"excluded":[["Senior Full-Stack Engineer","Bengaluru"],["Software Engineer I","Indianapolis, IN"],["Software Engineer I","Toronto, Canada"],["Civil Engineering Trainee","India"],["Hardware Benchmark Engineer","India"]],"requirements":["Required: Python\nMandatory Skills: Angular JS","Preferred Skills: Angular JS","Experience: 1–3 Years","Experience: 3-5 Years","Required Experience: 4–6 years of professional experience","Preferred Experience: 4–6 years"]}
        groups=[(g,*row) for g in ('visible','review','excluded') for row in fixtures[g]]
        jobs=postings({'jobs':[job(i+1,title,city) for i,(_,title,city) in enumerate(groups)]},'example')
        by={r['source_id']:r for r in jobs}
        for i,(group,title,_) in enumerate(groups,1):
            self.assertEqual(i in by,group!='excluded',title)
            if i in by:
                self.assertEqual(by[i]['description_review_only'],group=='review',title)
                self.assertEqual(by[i]['eligibility'],'unverified')
                if title in ('Software Engineer I','Software Engineer 1'):
                    self.assertTrue(by[i]['early_career_title'])
        self.assertEqual(len(postings({'jobs':[job(i,'Graduate Engineer Trainee','India') for i in range(1,9)]},'example')),5)

    def test_heads_and_experience(self):
        def check(jd):
            return review({'jd':jd,'title':'Full-Stack Developer','company':'Example','eligibility_reviewed':True,
                           'profile':{'facts':[{'id':'python','text':'Built a Python API.','skills':['Python']}]}})
        x=check("Preferred Skills: Angular JS.\nRequired: Python\nMandatory Skills: Angular JS .")
        self.assertEqual(x['required_coverage'],{'checked':2,'supported':1})
        self.assertIsNone(x['outreach'])
        x=check("Required: Python\nPreferred Skills: Angular JS")
        self.assertIsNotNone(x['outreach'])
        for band in ('Experience: 1–3 Years','Experience: 3-5 Years'):
            x=check("Required: Python\n"+band)
            self.assertTrue(any(y['evidence']==band and y['status']=='needs_review' for y in x['eligibility']['checks']))
        self.assertEqual(check("Required: Python\nRequired Experience: 4–6 Years")['eligibility']['status'],'mismatch')
        self.assertEqual(check("Required: Python\nPreferred Experience: 4–6 Years")['eligibility']['checks'][0]['status'],'preference_only')
        x=check("Mandatory Skills: one of Python, Angular JS or Go")
        self.assertIsNone(x['outreach'])
