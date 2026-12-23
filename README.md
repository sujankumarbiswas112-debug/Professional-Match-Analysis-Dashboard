# Pro Football Match Analysis Dashboard

Bangla-first Streamlit dashboard for personal football match research.

## Features
- Search teams and select team IDs through API-Football
- Recent 5/10 completed matches for both teams
- Last 5/10 head-to-head matches
- Manual xG/xGA input and Poisson probability model
- 1X2, Over 2.5, BTTS and top correct-score probabilities
- Fair odds and EV calculator
- Optional odds, injuries and lineup fetch by fixture ID
- Professional pre-match checklist and NO BET reminder

## Important data limitations
- API-Football free plan currently advertises 100 requests/day. Check current plan limits before use.
- Coverage varies by league and season.
- The standard API-Football fixture statistics list does not guarantee xG. This app does not fabricate xG. Enter xG from a source that explicitly publishes it.
- Odds, injuries and lineups may be unavailable for some competitions/fixtures.
- Model outputs are estimates, not guaranteed picks or financial/betting advice.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud
1. Upload `app.py`, `requirements.txt`, and `README.md` to a GitHub repository.
2. Create a Streamlit Community Cloud app from that repository.
3. Main file path: `app.py`
4. Add API key in App Settings -> Secrets:
```toml
API_FOOTBALL_KEY = "YOUR_API_KEY"
```
You can also paste the key into the sidebar during a session. Do not share your key publicly.

## Data provider
API-Football: https://www.api-football.com/
Documentation: https://www.api-football.com/documentation-v3
