"""The look of the result at the top of the demo page: risk scale and price cards.

These functions return HTML, which app.py shows with st.html(). The colours of
the rest of the page are in .streamlit/config.toml.
"""
PLUM, MUTED = "#6D2E5B", "#6E5D68"
GREY, PALE_GREY = "#6B6570", "#E9E4DC"

# level: (solid colour, pale colour)
LEVEL_COLOURS = {
    "Low": ("#3F6B3A", "#E1EDD9"),
    "Medium": ("#8A5A00", "#F9E8C4"),
    "High": ("#A32A2A", "#FBE0DC"),
}

CARD = "background:#FFFDF8; border:1px solid #E6DAC6; border-radius:12px; padding:16px 20px;"
SMALL = f"color:{MUTED}; font-size:0.9rem;"

HEADINGS_CSS = f"<style>h1, h2, h3 {{ color: {PLUM} !important; }}</style>"


def risk_badge(report):
    """The level in large text above a Low / Medium / High bar."""
    level = report["level"]
    known_level = level in LEVEL_COLOURS      # False for "Not enough information"
    colour = LEVEL_COLOURS[level][0] if known_level else GREY
    title = f"{level} risk" if known_level else level
    points = "1 point" if report["points"] == 1 else f"{report['points']} points"

    segments = ""
    for name, (solid, pale) in LEVEL_COLOURS.items():
        if name == level:
            look = f"background:{solid}; color:#FFFFFF; font-weight:700;"
        elif known_level:
            look = f"background:{pale}; color:{solid};"
        else:
            look = f"background:{PALE_GREY}; color:{GREY};"
        segments += (f'<div style="flex:1; text-align:center; padding:8px 0; border-radius:6px; {look}">'
                     f"{name}</div>")

    return (f'<div style="{CARD}">'
            f'<div style="color:{colour}; font-size:2rem; font-weight:700; line-height:1.2;">{title}</div>'
            f'<div style="{SMALL} margin:4px 0 14px;">{points} from warning signs, '
            f"{report['known']} of {report['checks']} checks answered</div>"
            f'<div style="display:flex; gap:6px;">{segments}</div></div>')


def price_cards(asking, price):
    """Asking rent and fair price, side by side. price comes from the report."""
    if price and price["fair"]:
        gap = round(price["gap"])
        side = "below" if gap < 0 else "above"
        fair = f"S${price['fair']:,.0f}"
        note = f"Asking rent is {abs(gap)}% {side} this" if gap else "Asking rent is about the same"
    else:
        fair, note = "Not available", "See the reason below"

    cards = ""
    for label, value, small in [("Asking rent", f"S${asking:,.0f}", "a month"), ("Fair price", fair, note)]:
        cards += (f'<div style="{CARD} flex:1 1 200px;"><div style="{SMALL}">{label}</div>'
                  f'<div style="color:{PLUM}; font-size:1.6rem; font-weight:700;">{value}</div>'
                  f'<div style="{SMALL}">{small}</div></div>')
    return f'<div style="display:flex; flex-wrap:wrap; gap:12px;">{cards}</div>'
