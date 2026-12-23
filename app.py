import streamlit as st
import requests
import pandas as pd
import numpy as np
import math
from datetime import date
import plotly.express as px

st.set_page_config(page_title="Pro Match Analysis", page_icon="⚽", layout="wide")

BASE = "https://v3.football.api-sports.io"

def get_api_key():
    key = ""
    try:
        key = st.secrets.get("API_FOOTBALL_KEY", "")
    except Exception:
        pass
    return key or st.session_state.get("api_key", "")

def api_get(endpoint, params, key):
    if not key:
        return None, "API key দিন।"
    try:
        r = requests.get(
            BASE + endpoint,
            headers={"x-apisports-key": key},
            params=params,
            timeout=25
        )
        if r.status_code != 200:
            return None, f"API error {r.status_code}: {r.text[:300]}"
        data = r.json()
        errors = data.get("errors")
        if errors:
            return None, f"API response error: {errors}"
        return data.get("response", []), None
    except Exception as e:
        return None, f"সংযোগ সমস্যা: {e}"

def safe_num(x):
    try:
        return float(x)
    except Exception:
        return None

def poisson_pmf(k, lam):
    return math.exp(-lam) * (lam ** k) / math.factorial(k)

def outcome_model(lh, la, max_goals=8):
    mat = np.zeros((max_goals + 1, max_goals + 1))
    for h in range(max_goals + 1):
        for a in range(max_goals + 1):
            mat[h, a] = poisson_pmf(h, lh) * poisson_pmf(a, la)
    total = mat.sum()
    mat = mat / total
    home = np.tril(mat, -1).sum()
    draw = np.trace(mat)
    away = np.triu(mat, 1).sum()
    over25 = sum(mat[h, a] for h in range(max_goals+1) for a in range(max_goals+1) if h+a >= 3)
    btts = sum(mat[h, a] for h in range(1,max_goals+1) for a in range(1,max_goals+1))
    return mat, home, draw, away, over25, btts

def fair_odds(p):
    return (1/p) if p and p > 0 else None

def match_rows(fixtures, team_id=None):
    rows=[]
    for item in fixtures or []:
        f=item.get("fixture",{})
        teams=item.get("teams",{})
        goals=item.get("goals",{})
        home=teams.get("home",{}); away=teams.get("away",{})
        rows.append({
            "তারিখ": str(f.get("date",""))[:10],
            "প্রতিযোগিতা": item.get("league",{}).get("name",""),
            "হোম": home.get("name",""),
            "অ্যাওয়ে": away.get("name",""),
            "স্কোর": f'{goals.get("home")}-{goals.get("away")}',
            "ভেন্যু": f.get("venue",{}).get("name",""),
            "fixture_id": f.get("id")
        })
    return pd.DataFrame(rows)

st.title("⚽ Pro Football Match Analysis Dashboard")
st.caption("H2H • Recent Form • xG • Odds • Injuries • Lineups • Probability • EV • Risk")

with st.sidebar:
    st.header("API সেটআপ")
    st.text_input("API-Football API Key", type="password", key="api_key",
                  help="আপনার API key এখানে দিন। Chat-এ key পাঠাবেন না।")
    st.caption("API key শুধু আপনার Streamlit session-এ ব্যবহার হবে। স্থায়ীভাবে রাখতে Streamlit Secrets ব্যবহার করুন.")
    st.markdown("[API-Football account ও key](https://www.api-football.com/)")
    st.divider()
    st.header("ডেটা সীমাবদ্ধতা")
    st.caption("Free plan-এ দৈনিক request limit থাকে। লিগভেদে stats/odds/injuries coverage আলাদা হতে পারে.")

key = get_api_key()

tabs = st.tabs(["ম্যাচ নির্বাচন", "Recent Form", "H2H 5–10", "xG ও Model", "Odds ও EV", "Injuries / Lineups", "বিশ্লেষণ রিপোর্ট"])

with tabs[0]:
    st.subheader("ম্যাচ ও টিম নির্বাচন")
    c1,c2 = st.columns(2)
    with c1:
        home_name = st.text_input("Home team নাম দিয়ে খুঁজুন", placeholder="যেমন Arsenal")
        if st.button("Home team খুঁজুন"):
            res,err=api_get("/teams",{"search":home_name},key)
            if err: st.error(err)
            else:
                st.session_state["home_search"]=res
        if st.session_state.get("home_search"):
            opts={f'{x["team"]["name"]} | ID {x["team"]["id"]}':x["team"]["id"] for x in st.session_state["home_search"]}
            selected=st.selectbox("Home team নির্বাচন",list(opts.keys()),key="hs")
            st.session_state["home_id"]=opts[selected]
    with c2:
        away_name = st.text_input("Away team নাম দিয়ে খুঁজুন", placeholder="যেমন Chelsea")
        if st.button("Away team খুঁজুন"):
            res,err=api_get("/teams",{"search":away_name},key)
            if err: st.error(err)
            else:
                st.session_state["away_search"]=res
        if st.session_state.get("away_search"):
            opts={f'{x["team"]["name"]} | ID {x["team"]["id"]}':x["team"]["id"] for x in st.session_state["away_search"]}
            selected=st.selectbox("Away team নির্বাচন",list(opts.keys()),key="as")
            st.session_state["away_id"]=opts[selected]
    c3,c4,c5=st.columns(3)
    with c3: league_id=st.number_input("League ID (ঐচ্ছিক)",min_value=0,value=0,step=1)
    with c4: season=st.number_input("Season year",min_value=2000,max_value=2035,value=date.today().year,step=1)
    with c5: fixture_id=st.number_input("Fixture ID (ঐচ্ছিক)",min_value=0,value=0,step=1)
    st.caption("টিম সার্চ করে নির্বাচন করুন। H2H ও সাম্প্রতিক ম্যাচের জন্য দুই টিম ID প্রয়োজন।")
    if st.button("এই ম্যাচের ডেটা লোড করুন",type="primary"):
        hid=st.session_state.get("home_id"); aid=st.session_state.get("away_id")
        if not hid or not aid:
            st.error("আগে Home ও Away team সার্চ করে নির্বাচন করুন।")
        else:
            st.session_state["selected_match"]={"home_id":hid,"away_id":aid,"league_id":int(league_id),"season":int(season),"fixture_id":int(fixture_id)}
            st.success("টিম নির্বাচন সংরক্ষিত। অন্য ট্যাবগুলোতে বিশ্লেষণ দেখুন।")
    if st.session_state.get("selected_match"):
        st.json(st.session_state["selected_match"])

def current_match():
    return st.session_state.get("selected_match")

with tabs[1]:
    st.subheader("দুই দলের সর্বশেষ ৫ বা ১০ ম্যাচ")
    m=current_match()
    n=st.radio("কত ম্যাচের ফর্ম দেখবেন?",[5,10],horizontal=True,key="form_n")
    if st.button("Recent Form ডেটা আনুন"):
        if not m: st.error("আগে ম্যাচ নির্বাচন করুন।")
        else:
            for side,tid in [("home",m["home_id"]),("away",m["away_id"])]:
                res,err=api_get("/fixtures",{"team":tid,"last":n,"status":"FT"},key)
                if err: st.error(err)
                else: st.session_state[f"{side}_recent"]=res
    for side,label in [("home","Home Team"),("away","Away Team")]:
        data=st.session_state.get(f"{side}_recent")
        if data is not None:
            st.markdown(f"**{label}**")
            df=match_rows(data)
            st.dataframe(df.drop(columns=["fixture_id"],errors="ignore"),use_container_width=True,hide_index=True)
            if len(df):
                st.caption(f"প্রাপ্ত ম্যাচ: {len(df)}")

with tabs[2]:
    st.subheader("Head-to-Head — শেষ ৫/১০ সাক্ষাৎ")
    m=current_match()
    h2hn=st.radio("H2H ম্যাচ সংখ্যা",[5,10],horizontal=True,key="h2hn")
    if st.button("H2H ডেটা আনুন"):
        if not m: st.error("আগে ম্যাচ নির্বাচন করুন।")
        else:
            res,err=api_get("/fixtures/headtohead",{"h2h":f'{m["home_id"]}-{m["away_id"]}',"last":h2hn},key)
            if err: st.error(err)
            else: st.session_state["h2h_data"]=res
    if st.session_state.get("h2h_data") is not None:
        df=match_rows(st.session_state["h2h_data"])
        st.dataframe(df.drop(columns=["fixture_id"],errors="ignore"),use_container_width=True,hide_index=True)
        if len(df):
            st.info(f"মোট পাওয়া H2H ম্যাচ: {len(df)}। সব প্রতিযোগিতার ম্যাচ আসতে পারে; league filter দিলে নির্দিষ্ট লিগে সীমাবদ্ধ করা যায়।")

with tabs[3]:
    st.subheader("xG input ও Probability Model")
    st.warning("গুরুত্বপূর্ণ: API-Football-এর সাধারণ fixture statistics তালিকায় xG নিশ্চিতভাবে নেই। তাই xG না পাওয়া গেলে এখানে নিজে নির্ভরযোগ্য xG source থেকে মান বসান। Dashboard কখনো অনুপস্থিত xG বানিয়ে দেখাবে না।")
    a,b=st.columns(2)
    with a:
        st.markdown("**Home team expected goals (λ)**")
        home_xg=st.number_input("Home xG",min_value=0.05,max_value=5.0,value=1.50,step=0.05)
        home_xga=st.number_input("Home xGA (opponent xG allowed)",min_value=0.05,max_value=5.0,value=1.20,step=0.05)
        home_form_xg=st.number_input("Home last 5/10 avg xG",min_value=0.0,max_value=5.0,value=1.50,step=0.05)
    with b:
        st.markdown("**Away team expected goals (λ)**")
        away_xg=st.number_input("Away xG",min_value=0.05,max_value=5.0,value=1.10,step=0.05)
        away_xga=st.number_input("Away xGA",min_value=0.05,max_value=5.0,value=1.35,step=0.05)
        away_form_xg=st.number_input("Away last 5/10 avg xG",min_value=0.0,max_value=5.0,value=1.10,step=0.05)
    st.caption("Model λ নির্ধারণে season xG, recent xG, opponent xGA, home advantage ও lineup context বিবেচনা করে নিজে final λ দিন। নিচের λ হলো আপনার ইনপুট।")
    lh=st.number_input("Final Home λ",min_value=0.05,max_value=5.0,value=float((home_xg+away_xga)/2),step=0.05)
    la=st.number_input("Final Away λ",min_value=0.05,max_value=5.0,value=float((away_xg+home_xga)/2),step=0.05)
    mat,ph,pd_,pa,po,btts=outcome_model(lh,la)
    c1,c2,c3=st.columns(3)
    c1.metric("Home Win",f"{ph*100:.1f}%")
    c2.metric("Draw",f"{pd_*100:.1f}%")
    c3.metric("Away Win",f"{pa*100:.1f}%")
    c4,c5=st.columns(2)
    c4.metric("Over 2.5",f"{po*100:.1f}%")
    c5.metric("BTTS Yes",f"{btts*100:.1f}%")
    st.markdown("**Correct Score — Top 10**")
    scores=sorted([(mat[h,a],f"{h}-{a}") for h in range(9) for a in range(9)],reverse=True)[:10]
    st.dataframe(pd.DataFrame([{"Score":s,"Probability":f"{p*100:.2f}%"} for p,s in scores]),use_container_width=True,hide_index=True)
    fig=px.imshow(mat,labels=dict(x="Away goals",y="Home goals",color="Probability"),x=list(range(9)),y=list(range(9)),text_auto=".1%")
    st.plotly_chart(fig,use_container_width=True)
    st.session_state["model_probs"]={"home":ph,"draw":pd_,"away":pa,"over25":po,"btts":btts,"lh":lh,"la":la}

with tabs[4]:
    st.subheader("Bookmaker Odds, Fair Odds ও EV")
    st.caption("API-তে odds coverage থাকলে fixture ID দিয়ে odds আনুন; না থাকলে bookmaker odds হাতে বসান।")
    m=current_match()
    if st.button("API থেকে odds আনুন"):
        if not m or not m.get("fixture_id"): st.error("Fixture ID দিন।")
        else:
            res,err=api_get("/odds",{"fixture":m["fixture_id"]},key)
            if err: st.error(err)
            else: st.session_state["odds_data"]=res
    if st.session_state.get("odds_data") is not None:
        st.json(st.session_state["odds_data"])
    probs=st.session_state.get("model_probs")
    st.markdown("**নিজের bookmaker odds বসান**")
    oc1,oc2,oc3=st.columns(3)
    with oc1: oh=st.number_input("Home odds",min_value=1.01,value=1.90,step=0.01)
    with oc2: od=st.number_input("Draw odds",min_value=1.01,value=3.40,step=0.01)
    with oc3: oa=st.number_input("Away odds",min_value=1.01,value=4.20,step=0.01)
    if probs:
        for label,p,odd in [("Home",probs["home"],oh),("Draw",probs["draw"],od),("Away",probs["away"],oa)]:
            fair=fair_odds(p); ev=(p*odd-1)*100
            st.write(f"**{label}:** Model probability {p*100:.1f}% • Fair odds {fair:.2f} • EV {ev:+.1f}%")
        st.caption("EV formula = (model probability × decimal odds − 1) × 100. Positive EV মানেই নিশ্চিত জয় নয়; model calibration ও bookmaker margin যাচাই জরুরি।")
    else:
        st.info("আগে xG ও Model ট্যাবে probability তৈরি করুন।")

with tabs[5]:
    st.subheader("Injuries ও Lineups")
    m=current_match()
    if st.button("Injuries / Lineups আনুন"):
        if not m or not m.get("fixture_id"): st.error("Fixture ID দিন।")
        else:
            for ep,k in [("/injuries","injuries_data"),("/fixtures/lineups","lineups_data")]:
                res,err=api_get(ep,{"fixture":m["fixture_id"]},key)
                if err: st.warning(f"{ep}: {err}")
                else: st.session_state[k]=res
    for k,label in [("injuries_data","Injuries"),("lineups_data","Lineups")]:
        if st.session_state.get(k) is not None:
            st.markdown(f"**{label}**")
            st.json(st.session_state[k])
    st.caption("Lineup সাধারণত kick-off-এর কাছাকাছি প্রকাশিত হয়। লিগভেদে injury data অনুপস্থিত থাকতে পারে।")

with tabs[6]:
    st.subheader("Professional Match Analysis — Decision Checklist")
    checks=[
        "Recent form (শেষ ৫/১০ ম্যাচ) দেখা হয়েছে",
        "H2H-এর sample size ও competition context যাচাই হয়েছে",
        "Home/Away split যাচাই হয়েছে",
        "Season xG এবং recent xG-এর source যাচাই হয়েছে",
        "xGA / defensive quality যাচাই হয়েছে",
        "Injuries, suspensions ও confirmed lineup দেখা হয়েছে",
        "Rest days, travel ও fixture congestion বিবেচনা হয়েছে",
        "Bookmaker odds ও margin তুলনা হয়েছে",
        "Fair odds বনাম market odds ও EV হিসাব হয়েছে",
        "সম্ভাব্য lineup/rotation ও motivation ঝুঁকি বিবেচনা হয়েছে",
        "ডেটা অসম্পূর্ণ হলে NO BET বিবেচনা করা হয়েছে"
    ]
    answers=[st.checkbox(x,key=f"chk{i}") for i,x in enumerate(checks)]
    done=sum(answers)
    st.metric("Checklist complete",f"{done}/{len(checks)}")
    if done==len(checks):
        st.success("সব চেক সম্পন্ন। তবুও এটি নিশ্চিত পিক নয়; মডেল ও বাজারের অনিশ্চয়তা থাকে।")
    else:
        st.info("অসম্পূর্ণ তথ্য থাকলে জোর করে পিক নেওয়ার বদলে অপেক্ষা / NO BET বিবেচনা করুন।")
    st.markdown("### রিপোর্ট নোট")
    st.text_area("নিজের বিশ্লেষণ ও সিদ্ধান্তের কারণ লিখুন",height=150)
    st.caption("এই Dashboard গবেষণা ও বিশ্লেষণের সহায়ক; এটি bookmaker-grade proprietary model নয় এবং লাভের নিশ্চয়তা দেয় না.")
