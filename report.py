import re, duckdb
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
import experiment as e
con = e.con
S = getSampleStyleSheet()
for n in ('BodyText','Code'): S[n].fontSize, S[n].leading = 9, 11.5
S['Code'].fontSize, S['Code'].leading, S['Code'].leftIndent = 6.8, 8.2, 0
story = []
H = lambda t, l=2: story.append(Paragraph(t, S[f'Heading{l}']))
P = lambda t: story.append(Paragraph(t, S['BodyText']))
B = lambda items: [story.append(Paragraph(t, S['BodyText'], bulletText='•')) for t in items]
def T(rows, widths=None):
    data = [[Paragraph(str(c), S['BodyText']) for c in r] for r in rows]
    story.extend([Table(data, colWidths=widths, repeatRows=1, style=[('GRID',(0,0),(-1,-1),.4,colors.grey),
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6e9ef')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),2),('RIGHTPADDING',(0,0),(-1,-1),2)]), Spacer(1,6)])

# 1. CFO memo
H('CFO memo: Zippto night delivery', 1)
P('<b>What I recommend:</b> Stop free delivery at night and charge Rs 25 to everyone. Keep night delivery in Bengaluru, and watch Mumbai closely. In Gurugram and Hyderabad, try two night stores in each city instead of four.')
H('Why (28 September to 22 November)', 3)
B(['We lose Rs 21.52 on each night order, but earn Rs 97.17 on each day order. A night order leaves Rs 48.71 after rider and packaging, while the night store costs Rs 70.23 per order.',
   'Free delivery brought 14.9% more night orders per user, but we made less: all-day contribution per user fell by Rs 7.47 (95% CI Rs 1.16 to 13.77). The extra orders faded from 36.6% in the first week to nothing in the eighth.',
   'Gurugram and Hyderabad get about 21 orders per store each night when customers pay the fee. They need about 36 to 38 to cover costs.'])
H('What it is worth (my model, per 8 weeks)', 3)
P('With free delivery for everyone, night delivery loses about Rs 8.9 lakh. With everyone paying, it loses about Rs 3.7 lakh. With two stores each in Gurugram and Hyderabad, it could make about Rs 1.5 lakh, if we keep all the orders.')
H('What could go wrong', 3)
B(['With fewer stores we may lose customers. Gurugram needs to keep about 88% of its orders and Hyderabad 84%. Check after four weeks, and close night delivery there if we fall short.',
   'We tested only the delivery fee, not what happens without night delivery.',
   'Night looks more punctual (80.3% against 66.6%) only because we promise 15 minutes instead of 10. At 10 minutes, night is on time just 28.4% of the time.',
   'Night orders are refunded more often (2.72% against 1.81%). Margin here does not deduct refunds; deducting them would make night look worse.',
   'We have only eight weeks of data since launch.'])
story.append(PageBreak())

H('M1 Data quality')
T([['Issue','Raw rows affected','Fix'],
 ['Duplicate order rows','3,702 (3,477 delivered, 123 refund, 102 cancelled)','One row per order_id; copies agree after time zone and city fixes'],
 ['UTC timestamps mixed with IST (all legacy_pos, ending Z)','102,224','Add 5h30m before assigning night/day and launch period'],
 ['City aliases, case and trailing spaces (13 spellings)','102,359','Map to 4 cities; all then match the store city'],
 ['Test orders (is_test, C_TEST_QA, Rs 1)','917 (900 after de-duplication)','Removed'],
 ['Refunds as negative rows (id ends -R)','10,128 (10,005 unique)','Not counted as orders; linked to the original order'],
 ['Cancelled orders','8,793 (8,691 after cleaning)','Excluded']], [190,130,200])
T([['Stage','Rows'],['Raw','340,249'],['After de-duplication','336,547'],['After removing test orders','335,647'],['Less 10,005 refund rows','325,642'],['Less 8,691 cancelled = delivered orders','316,981']], [220,80])
night_on_time = 'Night definition: 00:00 up to, not including, 04:00 IST. No delivered orders fall between 04:00 and 06:00.'
P(night_on_time)

H('M2 Unit economics since launch (Rs per order)')
df = con.sql("""WITH o AS (SELECT *, CASE WHEN hour(ts_ist)<4 THEN '1 Night 00-04' WHEN hour(ts_ist)<12 THEN '2 Morning 04-12'
 WHEN hour(ts_ist)<18 THEN '3 Afternoon 12-18' ELSE '4 Evening 18-24' END band FROM orders WHERE since_launch),
a AS (SELECT band, coalesce(city,'All') city, count(*) n, avg(gmv) g, avg(.22*(gmv-discount)) m, avg(delivery_fee) f,
 avg(net_revenue) nr, avg(rider_cost) r FROM o GROUP BY GROUPING SETS ((band),(band,city))),
s AS (SELECT coalesce(city,'All') city, sum(store_cost) sc FROM store_nights GROUP BY GROUPING SETS ((),(city)))
SELECT band, a.city, n, g, m, f, nr, r, 7 AS pack, CASE WHEN band LIKE '1%' THEN sc/n ELSE 0 END st,
 nr-r-7-CASE WHEN band LIKE '1%' THEN sc/n ELSE 0 END cm FROM a JOIN s ON s.city=a.city ORDER BY band, a.city""").fetchall()
T([['Hour band','City','Orders','GMV','Goods margin','Fee','Net revenue','Rider','Pack','Store','CM']] +
  [[r[0][2:], r[1], f'{r[2]:,}'] + [f'{float(x):.1f}' for x in r[3:]] for r in df], [78,58,40,36,40,32,44,32,26,36,34])
P('Net revenue = 22% of (GMV - discount) + delivery fee. Store cost = Rs 2,300 x 896 store-nights (16 stores x 56 nights), spread over night orders. No store-night was empty (minimum 10 orders). <b>Night orders are not margin-positive in any city.</b>')

H('M3 Answers')
ANS = [['#','Answer'],
 [1,'316,981 delivered orders'],
 [2,'Net GMV (Rs): 1 Bengaluru 32,123,771.74; 2 Mumbai 29,164,027.49; 3 Gurugram 17,017,372.66; 4 Hyderabad 16,815,852.52'],
 [3,'16.89%'],[4,'Night Rs 475.08; day Rs 575.30'],[5,'Night 80.31%; day 66.58% (promises differ: 15 vs 10 min)'],
 [6,'Night Rs -21.52; day Rs 97.17'],[7,'Hyderabad, Rs -52.14 per night order'],[8,'85.72%'],
 [9,'Night 2.72%; day 1.81%'],[10,'3,702'],[11,'102,224'],
 [12,'Free delivery 0.7467; control 0.6501; lift 14.85%']]
parts = re.split(r'(?m)^-- (Q\d+)\n', open('sql/02_questions.sql').read())[1:]
data = [['#','Answer','Query']] + [[str(n), Paragraph(x, S['BodyText']), Preformatted(q.strip(), S['Code'], maxLineLength=82)]
        for (n, x), q in zip(ANS[1:], parts[1::2])]
P('Queries run on the tables built by sql/01_clean.sql.')
story.append(Table(data, colWidths=[20,135,368], repeatRows=1, style=[('GRID',(0,0),(-1,-1),.4,colors.grey),('VALIGN',(0,0),(-1,-1),'TOP')]))
H('Cleaning SQL', 3)
story.append(Preformatted(open('sql/01_clean.sql').read(), S['Code'], maxLineLength=120))

H('M4 Experiment readout')
P(f'Unit: assigned user (42,000), including users with no orders. Sample ratio 20,902 control vs 21,098 free, p={e.srm_p:.3f}. City mix p={e.city_p:.3f}. Pre-launch orders and GMV are balanced. Signup tenure differs slightly (3 days, p=0.009); adjusting for tenure, city and pre-launch behaviour gives +0.097 night orders per user (0.067 to 0.126) and Rs -7.13 all-day contribution (-12.30 to -1.95), so conclusions hold.')
def stat(df):
    T([['Metric','Control','Free','Difference (95% CI)','Lift %','p']] + [[r.metric, f'{r.control:.4g}', f'{r.free:.4g}',
      f'{r["diff"]:.4g} ({r.lo:.4g} to {r.hi:.4g})', f'{r.lift_pct:.1f}', '&lt;0.001' if r.p < .001 else f'{r.p:.3f}']
      for _, r in df.iterrows()], [130,55,55,170,45,45])
stat(e.effects)
P('Conversion means at least one night order; its change is not significant, so the extra orders come from existing night users. Margin metrics here exclude fixed store cost, which the fee does not change.')
H('Novelty check: night orders per user by week', 3)
stat(e.weekly)
P(f'The lift falls by about {-e.slope.slope:.1f} points per week (p={e.slope.pvalue:.3f}), so the 8-week average overstates the lasting effect. Weekly intervals are not corrected for multiple comparisons.')

H('M5 Dashboard notes')
P('Filters: city, hour band, week, experiment group. Drill-down: city, store, order. Night store cost is shared by the selected fraction of night orders, so a group-filtered margin differs from the all-user scenario in the memo.')
H('M7 AI judgment')
B(['<b>Where AI helped:</b> Claude (Anthropic) profiled the data, wrote the cleaning SQL, the statistics, the dashboard and this draft.',
 '<b>Checks run:</b> delivered and night order counts matched between a pandas pass and the SQL; Q6 reconciles as 48.71 - 70.23 = -21.52; duplicate copies were tested for field conflicts; every refund was matched to an order.',
 '<b>Where AI was wrong:</b> an AI-written check for badly spelled cities flagged all 340,249 rows, because it compared lower-cased text with the capitalised original. The impossible total exposed it. A direct match against the 4 valid names gives 102,359.'])
SimpleDocTemplate('report.pdf', pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36).build(story)
