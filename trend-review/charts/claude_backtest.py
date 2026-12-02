"""주차별 소급 판정: ChatGPT안 / Claude안 / 권고안을 10/26~11/23 각 주에 적용한다.
실행: python3 trend-review/charts/claude_backtest.py  (저장소 루트에서, pandas 필요)
원본 8개 열만 읽는다. 바시티 두 표기는 합산하고, 결측 주는 관측 주 평균으로 처리한다."""
import numpy as np, pandas as pd
NUM = ['search_count', 'search_count_last_year', 'review_mentions', 'wishlist_adds', 'orders']
d = pd.read_csv('trend_weekly.csv', encoding='utf-8-sig')[['week_start', 'keyword'] + NUM]
d['keyword'] = d.keyword.replace({'바시티자켓': '바시티 재킷'})
g = d.groupby(['keyword', 'week_start'])[NUM].sum(min_count=1).reset_index()
W = sorted(g.week_start.unique())

def ups(s):
    """(상승 횟수, 두 주 모두 관측된 비교 횟수)"""
    v = s.values
    ob = [(v[i - 1], v[i]) for i in range(1, len(v)) if not np.isnan(v[i]) and not np.isnan(v[i - 1])]
    return sum(b > a for a, b in ob), len(ob)

def metrics(k, e):
    x = g[g.keyword == k].set_index('week_start').reindex(W)[NUM]
    r, p, s7 = x.iloc[e - 3:e + 1], x.iloc[e - 7:e - 3], x.iloc[e - 6:e + 1]
    gr = lambda c: r[c].mean() / p[c].mean() - 1
    s_up, s_n = ups(s7.search_count); r_up, r_n = ups(s7.review_mentions)
    return dict(kw=k, week=W[e], search=gr('search_count'), review=gr('review_mentions'), wish=gr('wishlist_adds'),
                rev_d=r.review_mentions.mean() - p.review_mentions.mean(), s_up=s_up, s_n=s_n, r_up=r_up, r_n=r_n,
                dens=r.review_mentions.sum() / r.search_count.sum() * 1000,
                yoy=r.search_count.mean() / r.search_count_last_year.mean(), ly=gr('search_count_last_year'))

def tab(m):
    return '시즌' if m['ly'] >= .3 else ('신규' if m['yoy'] >= 1.5 else '관찰')

def gpt(m):      # 검색 → 리뷰(+30%, +5건) → 찜
    if not (m['search'] >= .3 and m['s_up'] >= 4): return '-검색'
    if not (m['review'] >= .3 and m['rev_d'] >= 5): return '-리뷰'
    return tab(m) if m['wish'] >= .3 else '-찜'

def claude(m):   # 리뷰(+30%, 4/6 상승) → 밀도 10 → 찜
    if not (m['review'] >= .3 and m['r_up'] >= 4): return '-리뷰'
    if m['dens'] < 10: return '-밀도'
    return tab(m) if m['wish'] >= .3 else '-찜'

def merged(m):   # 리뷰(+30%, +5건, 관측 비교의 2/3 이상 상승) → 찜 → 검색, 검색·탭 미달이면 조기관찰
    rev = m['review'] >= .3 and m['rev_d'] >= 5 and m['r_n'] >= 4 and m['r_up'] / m['r_n'] >= 4 / 6
    sea = m['search'] >= .3 and m['s_n'] >= 4 and m['s_up'] / m['s_n'] >= 4 / 6
    if not rev: return '-리뷰'
    if m['wish'] < .3: return '-찜'
    if not sea: return '조기관찰'
    t = tab(m); return '조기관찰' if t == '관찰' else t

rows = []
for e in range(7, 12):
    for k in sorted(g.keyword.unique()):
        m = metrics(k, e); m.update(GPT=gpt(m), Claude=claude(m), 권고=merged(m)); rows.append(m)
t = pd.DataFrame(rows)
pd.set_option('display.width', 250)
for name in ['GPT', 'Claude', '권고']:
    print(f'[{name}]'); print(t.pivot(index='kw', columns='week', values=name).to_string(), '\n')
show = t[t.kw.isin(['스웨이드 로퍼', '체리레드 머플러'])]
print(show[['kw', 'week', 'search', 's_up', 's_n', 'review', 'rev_d', 'r_up', 'r_n', 'wish', 'dens', 'yoy']].round(3).to_string(index=False))
print('\n리뷰 +30% 이상인데 주평균 +5건 미만인 키워드·주차:', len(t[(t.review >= .3) & (t.rev_d < 5)]))
