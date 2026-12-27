"""M4: free night delivery vs control. Unit of analysis = assigned user (zeros kept)."""
import duckdb, numpy as np, pandas as pd
from scipy import stats

con = duckdb.connect(); con.execute(open('sql/01_clean.sql').read())
u = con.sql("""
SELECT a.customer_id, a.experiment_group g, c.city, date_diff('day', c.signup_date, DATE '2026-09-28') tenure,
 count(*) FILTER (NOT since_launch) pre_orders,
 coalesce(sum(gmv) FILTER (NOT since_launch),0) pre_gmv,
 count(*) FILTER (since_launch AND daypart='night') night_orders,
 count(*) FILTER (since_launch AND daypart='day') day_orders,
 coalesce(sum(gmv) FILTER (since_launch AND daypart='night'),0) night_gmv,
 coalesce(sum(net_revenue-rider_cost-packaging) FILTER (since_launch AND daypart='night'),0) night_cm,
 coalesce(sum(net_revenue-rider_cost-packaging) FILTER (since_launch),0) total_cm
FROM assignment a JOIN customers c USING(customer_id) LEFT JOIN orders o USING(customer_id)
GROUP BY ALL""").df()
u['converted'] = (u.night_orders > 0).astype(float)
T, C = u[u.g == 'free_delivery'], u[u.g == 'control']

def diff(name, a, b):
    d = a.mean() - b.mean(); se = np.sqrt(a.var()/len(a) + b.var()/len(b))
    return dict(metric=name, control=b.mean(), free=a.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se,
                lift_pct=100*d/b.mean() if b.mean() else np.nan, p=2*stats.norm.sf(abs(d/se)))

def ratio(name, num, den):
    """Per-order ratio, delta-method SE because orders cluster within users."""
    def f(x):
        r = x[num].sum()/x[den].sum(); e = x[num]-r*x[den]
        return r, e.var()/len(x)/x[den].mean()**2
    (rt, vt), (rc, vc) = f(T), f(C); d = rt-rc; se = np.sqrt(vt+vc)
    return dict(metric=name, control=rc, free=rt, diff=d, lo=d-1.96*se, hi=d+1.96*se,
                lift_pct=100*d/rc, p=2*stats.norm.sf(abs(d/se)))

balance = pd.DataFrame([diff(k, T[k], C[k]) for k in ['tenure','pre_orders','pre_gmv']])
srm_p = stats.chisquare([len(C), len(T)]).pvalue
city_p = stats.chi2_contingency(pd.crosstab(u.g, u.city))[1]
effects = pd.DataFrame(
    [diff(n, T[k], C[k]) for n, k in [('Night conversion','converted'),('Night orders/user','night_orders'),
      ('Day orders/user','day_orders'),('Night variable CM/user (Rs)','night_cm'),('All-day variable CM/user (Rs)','total_cm')]]
    + [ratio('Night AOV (Rs)','night_gmv','night_orders'), ratio('Night variable CM/order (Rs)','night_cm','night_orders')])

w = con.sql("""SELECT customer_id, week, count(*) n FROM orders WHERE since_launch AND daypart='night' GROUP BY 1,2""").df()
rows = []
for k in range(9, 17):
    n = u.customer_id.map(w[w.week == k].set_index('customer_id').n).fillna(0)
    rows.append(diff(f'Week {k}', n[u.g == 'free_delivery'], n[u.g == 'control']))
weekly = pd.DataFrame(rows)
slope = stats.linregress(range(9, 17), weekly.lift_pct)

if __name__ == '__main__':
    print(f'SRM p={srm_p:.3f}  city balance p={city_p:.3f}')
    for t in (balance, effects, weekly): print(t.round(4).to_string(index=False))
    print('lift slope pts/week', slope.slope, 'p', slope.pvalue)
