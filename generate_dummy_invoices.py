"""Generate safe, clearly marked sample invoices for local extraction testing."""
from pathlib import Path
import fitz

OUTPUT = Path(__file__).parent / "sample_invoices"
OUTPUT.mkdir(exist_ok=True)

INVOICES = [
    ("desert_cloud", "Desert Cloud Systems LLC", "DCS-2026-1058", "PO-007301", "02-Jul-2026", "01-Aug-2026", "AED", [
        ("HP EliteBook 840 G10", 3, 4100.00), ("USB-C Docking Station", 3, 525.00), ("Laptop Carrying Case", 3, 145.00)]),
    ("bluewave_office", "BlueWave Office Solutions FZE", "BW-INV-8831", "PO-007422", "04-Jul-2026", "03-Aug-2026", "AED", [
        ("Ergonomic Office Chair", 12, 890.00), ("Height Adjustable Desk", 6, 1750.00), ("Monitor Arm", 12, 260.00)]),
    ("vertex_security", "Vertex Security Technologies", "VST-61029", "PO-007518", "06-Jul-2026", "05-Aug-2026", "USD", [
        ("IP Security Camera", 16, 285.00), ("Network Video Recorder", 2, 1180.00), ("Installation Service", 1, 950.00)]),
    ("oasis_facilities", "Oasis Facilities Management LLC", "OFM-2026-771", "PO-007603", "08-Jul-2026", "07-Aug-2026", "AED", [
        ("Quarterly HVAC Maintenance", 1, 8500.00), ("Air Filter Replacement", 24, 95.00), ("Emergency Callout Service", 2, 450.00)]),
    ("northstar_consulting", "NorthStar Digital Consulting Ltd", "NSC-2026-204", "PO-007690", "10-Jul-2026", "09-Aug-2026", "EUR", [
        ("ERP Integration Workshop", 4, 1250.00), ("Solution Architecture", 32, 185.00), ("Technical Documentation", 1, 1400.00)]),
]

for slug, vendor, invoice, po, invoice_date, due_date, currency, items in INVOICES:
    subtotal = sum(quantity * unit_price for _, quantity, unit_price in items)
    tax = subtotal * 0.05
    total = subtotal + tax
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((45, 55), vendor, fontsize=18, fontname="hebo", color=(0.12, 0.37, 0.36))
    page.insert_text((45, 75), "Dubai, United Arab Emirates", fontsize=9)
    page.insert_text((45, 90), "TRN: 100000000000003 | +971 4 555 0100", fontsize=9)
    page.insert_text((45, 135), "INVOICE", fontsize=24, fontname="hebo")

    details = [("Invoice Number:", invoice), ("Invoice Date:", invoice_date), ("Due Date:", due_date),
               ("Purchase Order:", po), ("Currency:", currency), ("Payment Terms:", "Net 30")]
    y = 170
    for label, value in details:
        page.insert_text((45, y), label, fontsize=10, fontname="hebo")
        page.insert_text((175, y), value, fontsize=10)
        y += 20

    y = 325
    columns = [(45, "DESCRIPTION"), (350, "QTY"), (410, "UNIT PRICE"), (500, "LINE TOTAL")]
    for x, heading in columns:
        page.insert_text((x, y), heading, fontsize=8, fontname="hebo")
    page.draw_line((45, y + 7), (550, y + 7), color=(0.75, 0.75, 0.75))
    y += 30
    for description, quantity, unit_price in items:
        amount = quantity * unit_price
        page.insert_text((45, y), description, fontsize=9)
        page.insert_text((350, y), str(quantity), fontsize=9)
        page.insert_text((410, y), f"{unit_price:,.2f}", fontsize=9)
        page.insert_text((500, y), f"{amount:,.2f}", fontsize=9)
        y += 26

    y += 20
    for label, value in [("Subtotal:", subtotal), ("Sales Tax (5%):", tax), ("Total Amount Due:", total)]:
        page.insert_text((380, y), label, fontsize=10, fontname="hebo")
        prefix = f"{currency} " if label == "Total Amount Due:" else ""
        page.insert_text((500, y), f"{prefix}{value:,.2f}", fontsize=10, fontname="hebo" if prefix else "helv")
        y += 22

    page.insert_text((45, 790), "SAMPLE / DUMMY INVOICE - FOR PROTOTYPE TESTING ONLY", fontsize=8, color=(0.55, 0.2, 0.2))
    doc.save(OUTPUT / f"dummy_invoice_{slug}.pdf")
    doc.close()

print(f"Created {len(INVOICES)} invoices in {OUTPUT}")
