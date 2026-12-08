import csv
import shutil
import sqlite3
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path
from src.freight import ROOT, CAPACITY, generate, validate, pack, summarize, run

class FreightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        (cls.root/'data').mkdir()
        shutil.copytree(ROOT/'sql',cls.root/'sql')
        generate(cls.root/'data'/'shipments.csv')
        cls.shipments,cls.rejected=validate(cls.root/'data'/'shipments.csv')
        cls.metrics=run(cls.root)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_validation(self):
        self.assertEqual(len(self.shipments),540)
        self.assertEqual({r['reason'] for r in self.rejected},{'duplicate shipment','invalid load','unknown route'})
    def test_capacity_and_compatibility(self):
        for method in ['next_fit','first_fit_decreasing']:
            for t in pack(self.shipments,method):
                self.assertLessEqual(t['load_cm'],CAPACITY)
                self.assertEqual(t['load_cm'],sum(s.load_cm for s in t['shipments']))
                self.assertTrue(all(s.group==t['group'] for s in t['shipments']))
    def test_exactly_once(self):
        expected=Counter(s.shipment_id for s in self.shipments)
        for method in ['next_fit','first_fit_decreasing']:
            self.assertEqual(expected,Counter(s.shipment_id for t in pack(self.shipments,method) for s in t['shipments']))
    def test_savings_and_volume(self):
        b,o=self.metrics['baseline'],self.metrics['optimized']
        self.assertEqual(b['load_cm'],o['load_cm'])
        self.assertEqual(b['trucks']-o['trucks'],15)
        self.assertEqual(b['cost_cents']-o['cost_cents'],1264000)
        self.assertGreater(o['utilization_pct'],b['utilization_pct'])
    def test_database_integrity(self):
        with closing(sqlite3.connect(self.root/'outputs'/'freight.sqlite')) as con:
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(con.execute('SELECT method,count(*) FROM assignments GROUP BY method').fetchall(),[('next_fit',540),('optimized',540)])
            self.assertEqual(con.execute('SELECT count(*) FROM trucks WHERE load_cm>capacity_cm').fetchone()[0],0)
            self.assertEqual(con.execute('SELECT count(*) FROM assignments a JOIN trucks t USING(truck_id) JOIN shipments s USING(shipment_id) WHERE t.route<>s.route OR t.carrier<>s.carrier OR t.dispatch_date<>s.dispatch_date OR t.due_date<>s.due_date OR a.method<>t.method').fetchone()[0],0)
            self.assertEqual(con.execute('SELECT count(*) FROM trucks t JOIN (SELECT a.truck_id,sum(s.load_cm) AS actual FROM assignments a JOIN shipments s USING(shipment_id) GROUP BY a.truck_id) x USING(truck_id) WHERE x.actual<>t.load_cm').fetchone()[0],0)
            for method,trucks,load,util,cost,_,empty in con.execute('SELECT * FROM scenario_kpis'):
                m=self.metrics['baseline' if method=='next_fit' else 'optimized']
                self.assertEqual((trucks,load,util,cost,empty),(m['trucks'],m['load_cm']/100,m['utilization_pct'],m['cost_cents']/100,m['empty_km']))
    def test_rerun(self):
        self.assertEqual(run(self.root),self.metrics)
    def test_empty_input(self):
        self.assertEqual(summarize(pack([], 'next_fit'))['utilization_pct'],0)

if __name__=='__main__':unittest.main()
