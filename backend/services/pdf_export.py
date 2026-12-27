"""
services/pdf_export.py — ReportLab PDF generator for the travel itinerary.

Produces a styled PDF with:
  • Cover section (trip name, dates, traveler count)
  • Journey legs table with selected transport tiers
  • Day-wise itinerary
  • Hotel summary
  • Budget breakdown table + warnings box
"""

import io
from datetime import datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)

# ── Brand colours ──────────────────────────────────────────────────────────────
NAVY   = colors.HexColor('#1a2040')
INDIGO = colors.HexColor('#4149e6')
ORANGE = colors.HexColor('#f97316')
LIGHT  = colors.HexColor('#f0f4ff')
MUTED  = colors.HexColor('#6b7280')
WARN_BG = colors.HexColor('#fffbe6')
WARN_BORDER = colors.HexColor('#ffe58f')
WHITE  = colors.white


def generate_itinerary_pdf(itinerary: dict, trip_name: str = "") -> bytes:
    """
    Generate a ReportLab PDF from the itinerary dict.
    Returns raw PDF bytes ready to be streamed to the client.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )

    styles = _build_styles()
    story  = []

    # ── Cover ──────────────────────────────────────────────────────────────────
    origin      = itinerary.get("origin", "—")
    destination = itinerary.get("destination", "—")
    start_date  = itinerary.get("start_date", "")
    duration    = itinerary.get("duration_days", "?")
    travelers   = itinerary.get("num_travelers", 1)

    story.append(Paragraph("✈ Travel-Multi-Agent-AI", styles["brand"]))
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph(f"{origin} → {destination}", styles["title"]))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        f"{start_date} &nbsp;·&nbsp; {duration} day(s) &nbsp;·&nbsp; {travelers} traveller(s)",
        styles["subtitle"]
    ))
    story.append(HRFlowable(color=INDIGO, thickness=2, spaceAfter=0.4*cm))

    # ── Journey legs ───────────────────────────────────────────────────────────
    legs = itinerary.get("journey_legs") or []
    if legs:
        story.append(Paragraph("Journey Plan", styles["section"]))
        leg_data = [["Leg", "Mode / Tier", "From", "To", "Dep.", "Arr.", "Cost"]]
        for leg in legs:
            tier_str = f" ({leg.get('selected_tier')})" if leg.get("selected_tier") else ""
            mode_display = f"{str(leg.get('mode', '')).capitalize()}{tier_str}"
            row = [
                str(leg.get("leg_number", "?")),
                mode_display,
                _shorten(leg.get("from_location", "—"), 18),
                _shorten(leg.get("to_location", "—"), 18),
                leg.get("departure") or "—",
                leg.get("arrival") or "—",
                f"Rs. {int(leg.get('total_cost', 0)):,}",
            ]
            if leg.get("is_fallback"):
                row[1] += " *"
            leg_data.append(row)

        t = Table(leg_data, colWidths=[1*cm, 3.2*cm, 3.2*cm, 3.2*cm, 1.6*cm, 1.6*cm, 2.2*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0),  NAVY),
            ("TEXTCOLOR",   (0, 0), (-1, 0),  WHITE),
            ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, -1), 8),
            ("GRID",        (0, 0), (-1, -1), 0.3, colors.HexColor('#e5e7eb')),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
            ("ALIGN",       (0, 0), (-1, -1), "LEFT"),
            ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING",     (0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        story.append(Paragraph("* Via detour (no direct route)", styles["caption"]))
        story.append(Spacer(1, 0.5*cm))

    # ── Hotel ──────────────────────────────────────────────────────────────────
    hotel = itinerary.get("hotel")
    if hotel:
        story.append(Paragraph("Accommodation", styles["section"]))
        hotel_data = [
            ["Name", hotel.get("name", "—")],
            ["Stars", "★" * (hotel.get("stars", 3))],
            ["Rating", f"{hotel.get('rating', '—')}/5"],
            ["Price/night", f"Rs. {int(hotel.get('price_per_night', 0)):,}"],
            ["Total cost", f"Rs. {int(hotel.get('total_cost', 0)):,}"],
            ["Amenities", ", ".join(hotel.get("amenities", []))],
        ]
        ht = Table(hotel_data, colWidths=[4*cm, 12*cm])
        ht.setStyle(TableStyle([
            ("FONTNAME",    (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, -1), 9),
            ("GRID",        (0, 0), (-1, -1), 0.3, colors.HexColor('#e5e7eb')),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [WHITE, LIGHT]),
            ("PADDING",     (0, 0), (-1, -1), 6),
        ]))
        story.append(ht)
        story.append(Spacer(1, 0.5*cm))

    # ── Day-wise itinerary ─────────────────────────────────────────────────────
    days = itinerary.get("days") or []
    if days:
        story.append(Paragraph("Day-by-Day Itinerary", styles["section"]))
        for day in days:
            story.append(Paragraph(
                f"Day {day['day']} — {day.get('date', '')} | {day.get('location', '')}",
                styles["day_header"]
            ))
            if day.get("notes"):
                story.append(Paragraph(day["notes"], styles["note"]))
            for act in (day.get("places") or []):
                cost_str = "Free" if act.get("estimated_cost_per_person") == 0 \
                           else f"Rs. {int(act.get('estimated_cost_per_person', 0)):,}/person"
                story.append(Paragraph(
                    f"<b>{act.get('name')}</b> — {act.get('time_of_day', '').capitalize()} "
                    f"({act.get('duration_hours', '?')}h) | {cost_str}<br/>"
                    f"<font color='#6b7280'>{act.get('description', '')}</font>",
                    styles["activity"]
                ))
            story.append(Spacer(1, 0.3*cm))

    # ── Budget summary ─────────────────────────────────────────────────────────
    budget = itinerary.get("budget_summary")
    if budget:
        story.append(Paragraph("Budget Summary", styles["section"]))
        budget_data = [
            ["Category", "Amount"],
            ["Transport", f"Rs. {int(budget.get('transport_cost', 0)):,}"],
            ["Hotel",     f"Rs. {int(budget.get('hotel_cost', 0)):,}"],
            ["Activities",f"Rs. {int(budget.get('activity_cost', 0)):,}"],
            ["TOTAL",     f"Rs. {int(budget.get('total_cost', 0)):,}"],
            ["Budget",    f"Rs. {int(budget.get('budget_total', 0)):,}"],
        ]
        bt = Table(budget_data, colWidths=[6*cm, 6*cm])
        bt.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0),  NAVY),
            ("TEXTCOLOR",   (0, 0), (-1, 0),  WHITE),
            ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTNAME",    (0, 4), (-1, 4),  "Helvetica-Bold"),
            ("BACKGROUND",  (0, 4), (-1, 4),  LIGHT),
            ("FONTSIZE",    (0, 0), (-1, -1), 9),
            ("GRID",        (0, 0), (-1, -1), 0.3, colors.HexColor('#e5e7eb')),
            ("ALIGN",       (1, 0), (-1, -1), "RIGHT"),
            ("PADDING",     (0, 0), (-1, -1), 6),
        ]))
        story.append(bt)

        # Budget Warnings box
        warnings = itinerary.get("budget_warnings") or []
        if warnings or budget.get("shortfall", 0) > 0:
            story.append(Spacer(1, 0.3*cm))
            warn_text = "<br/>".join(warnings) if warnings else f"⚠️ Plan exceeds budget by Rs. {int(budget.get('shortfall', 0)):,}."
            wt = Table([[Paragraph(f"<b>Budget Warning:</b><br/>{warn_text}", styles["warning"])]], colWidths=[12*cm])
            wt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, WARN_BORDER),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(wt)

    # ── Footer ─────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 0.8*cm))
    story.append(HRFlowable(color=MUTED, thickness=0.5, spaceAfter=0.2*cm))
    story.append(Paragraph(
        f"Generated by Travel-Multi-Agent-AI · {datetime.now().strftime('%d %b %Y %H:%M')}",
        styles["caption"]
    ))

    doc.build(story)
    return buf.getvalue()


def _build_styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle("brand", parent=base["Normal"],
            fontSize=11, textColor=INDIGO, fontName="Helvetica-Bold",
            spaceAfter=2),
        "title": ParagraphStyle("title", parent=base["Normal"],
            fontSize=22, textColor=NAVY, fontName="Helvetica-Bold",
            spaceAfter=4, leading=26),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"],
            fontSize=10, textColor=MUTED, spaceAfter=6),
        "section": ParagraphStyle("section", parent=base["Normal"],
            fontSize=13, textColor=NAVY, fontName="Helvetica-Bold",
            spaceBefore=12, spaceAfter=6),
        "day_header": ParagraphStyle("day_header", parent=base["Normal"],
            fontSize=10, textColor=INDIGO, fontName="Helvetica-Bold",
            spaceBefore=8, spaceAfter=3),
        "note": ParagraphStyle("note", parent=base["Normal"],
            fontSize=8, textColor=MUTED, spaceAfter=3),
        "activity": ParagraphStyle("activity", parent=base["Normal"],
            fontSize=8.5, textColor=colors.HexColor('#1f2937'),
            spaceAfter=4, leftIndent=12, leading=12),
        "caption": ParagraphStyle("caption", parent=base["Normal"],
            fontSize=7, textColor=MUTED, alignment=1),
        "warning": ParagraphStyle("warning", parent=base["Normal"],
            fontSize=8.5, textColor=colors.HexColor('#856404'), leading=12),
    }


def _shorten(text: str, max_len: int) -> str:
    return text if len(text) <= max_len else text[:max_len - 1] + "…"
