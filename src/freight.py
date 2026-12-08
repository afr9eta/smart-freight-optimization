"""Local freight planning demo: validate shipments, pack trucks and build reporting tables."""
import csv
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import random
from html import escape

ROOT = Path(__file__).resolve().parents[1]
# A standard planning capacity of 13.60 loading metres; integer units avoid rounding errors.
CAPACITY = 1360
ROUTES = {
    'R01': ('Tangier', 'Casablanca', 340, 105000, 45),
    'R02': ('Tangier', 'Rabat', 250, 78000, 30),
    'R03': ('Casablanca', 'Marrakech', 245, 76000, 25),
}
FIELDS = ['shipment_id','route','dispatch_date','due_date','actual_delivery_date','carrier','load_cm']

@dataclass(frozen=True)
class Shipment:
    shipment_id: str
    route: str
    dispatch_date: str
    due_date: str
    actual_delivery_date: str
    carrier: str
    load_cm: int

    @property
    def group(self):
        # Consolidate only identical routes, dispatch dates, deadlines and carriers.
        return self.route, self.dispatch_date, self.due_date, self.carrier


def generate(path):
    rng = random.Random(42)
    rows = []
    start = date(2026, 10, 5)
    pattern = [680, 544, 816, 408, 544, 272, 680, 408, 272]
    for day in range(10):
        dispatch = start + timedelta(days=day)
        due = dispatch + timedelta(days=1)
        for route in ROUTES:
            for carrier in ('C01','C02'):
                loads = pattern.copy()
                rng.shuffle(loads)
                for load in loads:
                    rows.append(dict(zip(FIELDS,[f'S{len(rows)+1:04d}',route,dispatch.isoformat(),due.isoformat(),(due + timedelta(days=rng.choices([0,1,2],[80,15,5])[0])).isoformat(),carrier,load])))
    rows += [dict(rows[0]), {**rows[1], 'shipment_id':'BAD01','load_cm':1500}, {**rows[2], 'shipment_id':'BAD02','route':'UNKNOWN'}]
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)


def validate(path):
    good, rejected, seen = [], [], set()
    with path.open(newline='') as f:
        for row in csv.DictReader(f):
            try:
                s=Shipment(row['shipment_id'].strip(),row['route'].strip(),row['dispatch_date'].strip(),row['due_date'].strip(),row['actual_delivery_date'].strip(),row['carrier'].strip(),int(row['load_cm']))
                if not s.shipment_id or not s.carrier: raise ValueError('missing identifier')
                if s.shipment_id in seen: raise ValueError('duplicate shipment')
                if s.route not in ROUTES: raise ValueError('unknown route')
                if not 0 < s.load_cm <= CAPACITY: raise ValueError('invalid load')
                dates=[date.fromisoformat(x) for x in (s.dispatch_date,s.due_date,s.actual_delivery_date)]
                if dates[1]<dates[0] or dates[2]<dates[0]: raise ValueError('invalid chronology')
                good.append(s);seen.add(s.shipment_id)
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                rejected.append({**row,'reason':str(exc)})
    return good,rejected


def pack(shipments, method):
    if method not in ('next_fit','first_fit_decreasing'): raise ValueError('unknown packing method')
    groups=defaultdict(list)
    for s in shipments: groups[s.group].append(s)
    trucks=[]
    for group, items in sorted(groups.items()):
        if method=='first_fit_decreasing': items=sorted(items,key=lambda s:(-s.load_cm,s.shipment_id))
        bins=[]
        for s in items:
            candidates=range(len(bins)) if method=='first_fit_decreasing' else range(max(0,len(bins)-1),len(bins))
            selected=next((i for i in candidates if bins[i][0]+s.load_cm<=CAPACITY),None)
            if selected is None: bins.append([s.load_cm,[s]])
            else: bins[selected][0]+=s.load_cm;bins[selected][1].append(s)
        for load, members in bins:
            trucks.append({'truck_id':f'{method}-{len(trucks)+1:04d}','method':method,'group':group,'load_cm':load,'shipments':members})
    return trucks


def summarize(trucks):
    count=len(trucks); load=sum(t['load_cm'] for t in trucks)
    return {'trucks':count,'load_cm':load,'utilization_pct':round(100*load/(count*CAPACITY),2) if count else 0,'cost_cents':sum(ROUTES[t['group'][0]][3] for t in trucks),'empty_km':sum(ROUTES[t['group'][0]][4] for t in trucks),'loaded_km':sum(ROUTES[t['group'][0]][2] for t in trucks)}


def write_csv(path,rows,fields):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)


def run(root=ROOT):
    data=root/'data';out=root/'outputs';data.mkdir(exist_ok=True);out.mkdir(exist_ok=True)
    source=data/'shipments.csv'
    if not source.exists(): generate(source)
    shipments,rejected=validate(source)
    write_csv(out/'rejected_shipments.csv',rejected,FIELDS+['reason'])
    baseline=pack(shipments,'next_fit'); optimized=pack(shipments,'first_fit_decreasing')
    b,o=summarize(baseline),summarize(optimized)
    # Keep the baseline for any group where the heuristic performs worse.
    bg=defaultdict(list);og=defaultdict(list)
    for t in baseline:bg[t['group']].append(t)
    for t in optimized:og[t['group']].append(t)
    chosen=[]
    for group in sorted(bg):
        for t in (og[group] if len(og[group])<=len(bg[group]) else bg[group]):
            chosen.append({**t,'method':'optimized','truck_id':f'optimized-{len(chosen)+1:04d}'})
    optimized=chosen;o=summarize(optimized)
    result={'accepted_shipments':len(shipments),'rejected_rows':len(rejected),'baseline':b,'optimized':o,'truck_savings':b['trucks']-o['trucks'],'cost_savings_cents':b['cost_cents']-o['cost_cents'],'empty_km_savings':b['empty_km']-o['empty_km'],'on_time_pct':round(100*sum(s.actual_delivery_date<=s.due_date for s in shipments)/len(shipments),2) if shipments else 0}
    (out/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    db=out/'freight.sqlite'
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript((root/'sql'/'schema.sql').read_text())
        con.executemany('INSERT INTO routes VALUES (?,?,?,?,?,?)',[(k,*v) for k,v in ROUTES.items()])
        con.executemany('INSERT INTO shipments VALUES (?,?,?,?,?,?,?)',[(s.shipment_id,s.route,s.dispatch_date,s.due_date,s.actual_delivery_date,s.carrier,s.load_cm) for s in shipments])
        for t in baseline+optimized:
            route,dispatch,due,carrier=t['group']
            con.execute('INSERT INTO trucks VALUES (?,?,?,?,?,?,?,?)',(t['truck_id'],t['method'],route,dispatch,due,carrier,t['load_cm'],CAPACITY))
            con.executemany('INSERT INTO assignments VALUES (?,?,?)',[(t['method'],t['truck_id'],s.shipment_id) for s in t['shipments']])
        con.executescript((root/'sql'/'analytics.sql').read_text())
        for view in ('scenario_kpis','route_kpis','carrier_kpis','shipment_assignments'):
            cur=con.execute('SELECT * FROM '+view); fields=[d[0] for d in cur.description];write_csv(out/f'{view}.csv',[dict(zip(fields,row)) for row in cur],fields)
    dashboard(result,out)
    return result


def dashboard(m,out):
    b,o=m['baseline'],m['optimized']
    rows=[('Trucks',b['trucks'],o['trucks']),('Utilization (%)',b['utilization_pct'],o['utilization_pct']),('Transport cost (EUR)',f"{b['cost_cents']/100:,.2f}",f"{o['cost_cents']/100:,.2f}"),('Empty mileage (km)',b['empty_km'],o['empty_km'])]
    table=''.join(f'<tr><td>{escape(str(k))}</td><td>{a}</td><td>{z}</td></tr>' for k,a,z in rows)
    cards=''.join(f'<div class="card"><small>{k}</small><strong>{v}</strong></div>' for k,v in [('Accepted shipments',m['accepted_shipments']),('Trucks avoided',m['truck_savings']),('Modeled cost savings (EUR)',f"{m['cost_savings_cents']/100:,.0f}"),('Historical on-time (%)',m['on_time_pct'])])
    bars=''.join(f'<p>{name}: {x["utilization_pct"]}%</p><div class="track"><div style="width:{x["utilization_pct"]}%"></div></div>' for name,x in [('Baseline',b),('Optimized',o)])
    route_rows=''
    with (out/'route_kpis.csv').open() as f:
        for r in csv.DictReader(f):route_rows+='<tr>'+''.join(f'<td>{escape(str(r[k]))}</td>' for k in ('route','method','trucks','utilization_pct','cost_eur','empty_km'))+'</tr>'
    (out/'dashboard.html').write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Smart Freight | Planning report</title><style>body{{font:16px system-ui;background:#eef3f7;color:#14283b;margin:0}}main{{max-width:1000px;margin:auto;padding:35px 20px}}h1{{margin-bottom:8px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}}.card,section{{background:white;border:1px solid #dce4eb;border-radius:10px;padding:20px;margin:12px 0}}strong{{display:block;font-size:28px;margin-top:10px}}small{{color:#526779}}table{{width:100%;border-collapse:collapse}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #e1e8ef}}.track{{background:#e2e8f0;height:16px;border-radius:8px;overflow:hidden}}.track div{{height:100%;background:#167b85}}.muted{{color:#526779}}.scroll{{overflow-x:auto}}</style><main><p class="muted">LOGISTICS ANALYTICS / DEMO DATA</p><h1>Smart Freight Planning</h1><p>Next-fit baseline versus consolidation by compatible route, carrier and delivery window.</p><div class="cards">{cards}</div><section><h2>Scenario comparison</h2><table><thead><tr><th>Metric</th><th>Baseline</th><th>Optimized</th></tr></thead><tbody>{table}</tbody></table><h3>Loading capacity utilization</h3>{bars}</section><section class="scroll"><h2>Route performance</h2><table><thead><tr><th>Route</th><th>Scenario</th><th>Trucks</th><th>Fill %</th><th>Cost EUR</th><th>Empty km</th></tr></thead><tbody>{route_rows}</tbody></table></section><p class="muted">Synthetic shipments; costs and empty kilometres are modeled per trip. Historical delivery performance is unchanged by the simulation. Capacity is measured in loading metres, not weight or volume.</p></main></html>''')

if __name__=='__main__': print(json.dumps(run(),indent=2))
