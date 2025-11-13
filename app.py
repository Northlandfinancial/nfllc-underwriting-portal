# --------------------------------------------------------------
# NFLLC Dealer Underwriting Portal – FINAL 2025
# --------------------------------------------------------------
from flask import Flask, render_template, request, send_file, redirect, url_for
from datetime import datetime
import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER

# ---------- Flask app ----------
app = Flask(__name__)
app.secret_key = "nfllc-2025"
PACKETS_FOLDER = "packets"
os.makedirs(PACKETS_FOLDER, exist_ok=True)


# ---------- Helper: safe float ----------
def safe_float(s, default=0.0):
    try:
        return float(s) if s else default
    except:
        return default


# ---------- Business Logic ----------
def calculate_structure(data):
    try:
        # ----- INPUTS -----
        cash_price       = safe_float(data.get('cash_price'))
        taxes            = safe_float(data.get('taxes'))
        doc_fees         = safe_float(data.get('doc_fees'))
        title_reg        = safe_float(data.get('title_reg'))
        cash_down        = safe_float(data.get('cash_down'))
        trade_allow      = safe_float(data.get('trade_allow'))
        trade_owed       = safe_float(data.get('trade_owed'))
        gap              = safe_float(data.get('gap'))
        service_contract = safe_float(data.get('service_contract'))
        credit_life      = safe_float(data.get('credit_life'))
        disability       = safe_float(data.get('disability'))
        other_ins        = safe_float(data.get('other_ins'))
        gross_income     = safe_float(data.get('gross_income'))
        wholesale_price  = safe_float(data.get('wholesale_price'))

        # ----- CALCULATIONS -----
        total_cash_price = (cash_price + taxes + doc_fees + title_reg +
                            gap + service_contract + credit_life +
                            disability + other_ins)

        net_trade = max(trade_allow - trade_owed, 0)
        financed  = total_cash_price - cash_down - net_trade

        ltv = (financed / wholesale_price * 100) if wholesale_price > 0 else 0

        # 25.99 % APR, 36 months
        r = 0.2599 / 12
        payment = financed * (r * (1 + r)**36) / ((1 + r)**36 - 1)
        payment = round(payment)

        pti = (payment / gross_income * 100) if gross_income > 0 else 0

        # ----- FEE (your 30-loan pattern) -----
        fee = financed * 0.20
        if financed > 10000:
            fee = max(fee, 2500)
        if financed > 17000:
            fee = max(fee, 2500)
        credit = data.get('credit_score', '').strip()
        if credit.isdigit() and 400 <= int(credit) <= 500:
            fee = max(fee, 5000)
        elif credit.upper() == "N/A":
            fee = max(fee, 2500)
        fee = min(fee, 7000)

        # ----- STATUS -----
        standard = (data.get('term_months') == '36' and data.get('apr') == '25.99')
        if standard and ltv <= 125 and pti <= 35:
            status = "APPROVED"
            symbol = "green_arrow.jpg"
            msg    = "Estimated Structure Ready — Proceed to Contract"
        else:
            status = "CAUTION"
            symbol = "caution.jpg"
            msg    = "Contact Northland Financial for Further Structure"

        return {
            'total_cash_price': round(total_cash_price),
            'net_trade'       : round(net_trade),
            'financed'        : round(financed),
            'ltv'             : round(ltv, 1),
            'pti'             : round(pti, 1),
            'fee'             : round(fee),
            'payment'         : payment,
            'status'          : status,
            'symbol'          : symbol,
            'message'         : msg
        }
    except Exception as e:
        print("Calc error:", e)
        return None


# ---------- Routes ----------
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        calc = calculate_structure(request.form)
        if not calc:
            return render_template("error.html", message="Please fill in all required fields (marked with *).")

        # ----- PDF (ReportLab) -----
        pdf_path = os.path.join(PACKETS_FOLDER,
                                f"nfllc_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        doc = SimpleDocTemplate(pdf_path, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []

        # Logo
        try:
            logo = Image("static/logo.png", width=1.5*inch, height=1.5*inch)
            logo.hAlign = 'CENTER'
            story.append(logo)
        except:
            pass
        story.append(Spacer(1, 0.2*inch))

        # Title
        title = ParagraphStyle('Title', parent=styles['Heading1'],
                               alignment=TA_CENTER, fontSize=16)
        story.append(Paragraph("NFLLC Underwriting Packet", title))
        story.append(Spacer(1, 0.2*inch))

        # Customer
        cust = f"{request.form.get('last_name','')} {request.form.get('first_name','')}"
        if request.form.get('co_last_name'):
            cust += f" & {request.form.get('co_last_name','')} {request.form.get('co_first_name','')}"
        story.append(Paragraph(f"Customer: {cust}", styles['Normal']))
        story.append(Paragraph(f"Address: {request.form.get('address','')}, "
                               f"{request.form.get('city','')}, {request.form.get('state','')} "
                               f"{request.form.get('zip','')}", styles['Normal']))
        story.append(Paragraph(f"Prior Address (<2 yrs): {request.form.get('prior_address','N/A')}",
                               styles['Normal']))
        story.append(Paragraph(f"Employment: {request.form.get('employer','')}, "
                               f"Time: {request.form.get('time_yrs','')} yrs "
                               f"{request.form.get('time_mon','')} mo", styles['Normal']))
        story.append(Paragraph(f"Prior Employment (<2 yrs): {request.form.get('prior_employer','N/A')}",
                               styles['Normal']))
        story.append(Paragraph(f"Gross Income: ${request.form.get('gross_income','')}",
                               styles['Normal']))
        story.append(Spacer(1, 0.1*inch))

        # Vehicle & Pricing
        story.append(Paragraph(f"Vehicle: {request.form.get('year','')} "
                               f"{request.form.get('make','')} {request.form.get('model','')}",
                               styles['Normal']))
        story.append(Paragraph(f"Wholesale: ${request.form.get('wholesale_price','')} | "
                               f"MSRP: ${request.form.get('msrp','')}", styles['Normal']))
        story.append(Paragraph(f"Cash Price: ${request.form.get('cash_price','')} + Add-ons",
                               styles['Normal']))
        story.append(Paragraph(f"Down: ${request.form.get('cash_down','')} | "
                               f"Net Trade: ${calc['net_trade']}", styles['Normal']))
        story.append(Paragraph(f"FINANCED: ${calc['financed']:,}", styles['Normal']))
        story.append(Paragraph(f"LTV: {calc['ltv']}% | PTI: {calc['pti']}%", styles['Normal']))
        story.append(Paragraph(f"NFLLC FEE: ${calc['fee']:,}", styles['Normal']))
        story.append(Paragraph(f"Monthly: ${calc['payment']:,} (36 mo @ 25.99%)", styles['Normal']))
        story.append(Paragraph(f"STATUS: {calc['status']} - {calc['symbol']}", styles['Normal']))
        story.append(Paragraph(calc['message'], styles['Normal']))
        story.append(Spacer(1, 0.2*inch))

        # FULL BINDER (your exact text)
        story.append(Paragraph("COMPLIANCE BINDER 2024", styles['Heading2']))
        binder = [
            "Northland Financial LLC",
            "Compliance Policy Binder 2024",
            "Effective as of 07/01/2024",
            "PO Box 637 • Webster, South Dakota 57274",
            "Phone: (605) 345-6272",
            "",
            "UNDERWRITING STANDARDS & GUIDELINES",
            "1. Eligibility Criteria",
            "• Minimum Credit Score: No minimum credit score required.",
            "• Income Requirements: Applicants must have a monthly source of income.",
            "• Employment Status: Acceptable employment statuses include full-time, part-time, self-employed, or any other consistent income source.",
            "• Debt-to-Income Ratio (DTI): No specific DTI ratio required.",
            "• Residency: Applicants must provide a mailing address.",
            "",
            "2. Loan Types and Terms",
            "• Loan Amounts: Generally, loans are available up to $20,000 but not limited to $20,000.",
            "• Interest Rates: Typically, the interest rate is 25.99%.",
            "• Repayment Terms: Typical repayment terms are up to 4 years.",
            "• Loan-to-Value Ratio (LTV): There is no set loan to value.",
            "",
            "3. Documentation Requirements",
            "• Photo ID: Customer must have a non-expired photo ID.",
            "• Credit Report: Credit reports will be obtained to include OFAC checks.",
            "• Collateral Valuation: It is recommended the vehicle have a book sheet showing JD Power Retail, Wholesale, and Clean Trade, but is not a requirement. As some collateral cannot be valued from JD Power.",
            "",
            "4. Credit Evaluation Process",
            "• Credit History: Credit history will be reviewed but will have no impact on loan approval.",
            "• Payment History: Not applicable; approval is not based on prior payment history.",
            "• Bankruptcy and Foreclosure: Previous bankruptcies or foreclosures do not impact eligibility.",
            "",
            "5. Risk Assessment",
            "• Risk Categories: Risk is primarily assessed based on the stability of the applicant's income.",
            "• Risk Mitigation: Higher-risk borrowers may be required to provide additional proof of income stability, a higher down payment, or a co-applicant.",
            "• Collateral Requirements: The vehicle being financed serves as collateral."
        ]
        for line in binder:
            story.append(Paragraph(line, styles['Normal']))

        doc.build(story)

        return render_template("result.html",
                               calc=calc,
                               data=request.form,
                               pdf_path=os.path.basename(pdf_path))

    return render_template("form.html")


@app.route("/download/<filename>")
def download(filename):
    fp = os.path.join(PACKETS_FOLDER, filename)
    if os.path.exists(fp):
        return send_file(fp, as_attachment=True, download_name="NFLLC_Packet.pdf")
    return redirect(url_for('index'))


@app.route("/owner")
def owner_dashboard():
    packets = [f for f in os.listdir(PACKETS_FOLDER) if f.endswith(".pdf")]
    return render_template("owner.html", packets=packets)


# ---------- Friendly error page ----------
@app.errorhandler(500)
def internal_error(error):
    return render_template("error.html", message="An internal error occurred. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)