"""Generate 4 realistic regulatory circular PDFs into ./samples/ for RegWatch."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


CIRCULARS = [
    {
        "filename": "rbi_cyber_incident_reporting_2025.pdf",
        "regulator": "RBI",
        "circular_no": "RBI/2025-26/114/DoS.CSITEG",
        "title": "Master Direction on Cyber Resilience, Incident Reporting, and Digital Payment Security Controls",
        "issue_date": "2026-10-15",
        "effective_date": "2026-12-10",
        "preamble": (
            "Reserve Bank of India (Department of Supervision) issues these directions to all Scheduled Commercial Banks, "
            "Payment System Operators, and Regulated Entities (REs) to strengthen cyber resilience and timely incident disclosure."
        ),
        "clauses": [
            ("Para 1.1", "Every Regulated Entity shall establish a 24x7 Security Operations Centre (SOC) capable of real-time correlation across core banking, payment switch, and cloud workloads."),
            ("Para 1.2", "All Regulated Entities must report any unusual cyber security incident to the RBI CSITEG portal and CERT-In within 6 hours of detection of the incident."),
            ("Para 1.3", "Where full root cause details are unavailable at initial filing, the RE shall submit an interim report within 6 hours and a detailed forensic report within 72 hours."),
            ("Para 1.4", "The Chief Information Security Officer (CISO) shall certify the accuracy of every cyber incident closure report prior to submission to the Supervisor."),
            ("Para 2.1", "Critical cyber incident forensic artifacts, including volatile memory dumps and network packet captures, must be preserved unaltered for a minimum period of 365 days."),
            ("Para 2.2", "Regulated Entities shall maintain immutable, tamper-evident audit logs for all core payment systems for at least 180 days in append-only storage."),
            ("Para 2.3", "All payment system transaction data, including end-to-end customer leg records, shall be stored exclusively in servers located within India."),
            ("Para 3.1", "Critical security vulnerabilities with CVSS score 9.0 or higher must be patched across internet-facing payment infrastructure within 48 hours of advisory publication."),
            ("Para 3.2", "Regulated Entities shall conduct independent red-team exercises on critical payment switches at least once every 12 months by CERT-In empaneled auditors."),
            ("Para 3.3", "External-facing payment APIs and mobile banking applications shall undergo vulnerability assessment and penetration testing semi-annually."),
            ("Para 4.1", "Multi-factor authentication (MFA) using hardware cryptographic tokens shall be mandatory for all privileged administrative access to payment switches and HSMs."),
            ("Para 4.2", "Privileged user access rights to production payment databases must be reviewed and recertified at least once every quarter."),
            ("Para 4.3", "Regulated Entities shall not permit direct internet connectivity from core banking or settlement database tiers."),
            ("Para 5.1", "Every Regulated Entity shall maintain air-gapped, offline, and immutable backups of critical ledger systems tested for restoration every quarter."),
            ("Para 5.2", "Disaster recovery failover drills for critical payment systems shall be executed semi-annually with a Recovery Time Objective (RTO) not exceeding 2 hours."),
            ("Para 5.3", "All endpoints accessing payment infrastructure must enforce Endpoint Detection and Response (EDR) agents and disable unauthorized removable media."),
            ("Para 6.1", "Regulated Entities must implement real-time anomaly detection to block automated credential stuffing and anomalous high-velocity fund transfers."),
            ("Para 6.2", "Third-party payment aggregators integrated with the RE shall be contractually required to notify the RE of any security breach within 2 hours of discovery."),
            ("Para 6.3", "The Board Audit Committee shall review open critical cyber audit observations and incident SLA breaches on a quarterly basis."),
            ("Para 7.1", "Regulated Entities shall conduct mandatory annual phishing simulation and cyber hygiene training for all employees and privileged contractors."),
            ("Para 7.2", "Dormant administrative accounts not used for 30 consecutive days must be automatically disabled and audited."),
            ("Para 7.3", "Any unauthorized modification to production payment gateway binaries shall trigger an immediate automated containment alert to the CISO."),
        ],
    },
    {
        "filename": "sebi_csirf_security_controls_2025.pdf",
        "regulator": "SEBI",
        "circular_no": "SEBI/HO/ITD-1/ITD_CSCEXT/P/CIR/2025/089",
        "title": "Cybersecurity and Cyber Resilience Framework (CSCRF) for SEBI Regulated Entities",
        "issue_date": "2026-10-25",
        "effective_date": "2027-01-15",
        "preamble": (
            "Securities and Exchange Board of India mandates Market Infrastructure Institutions (MIIs), Stock Brokers, "
            "and Depository Participants to adhere to the standardized Cybersecurity and Cyber Resilience Framework."
        ),
        "clauses": [
            ("Clause 1(a)", "Every Qualified Regulated Entity shall appoint a designated Chief Information Security Officer (CISO) who shall report directly to the Managing Director or Board Risk Committee."),
            ("Clause 1(b)", "Regulated Entities must onboard to the SEBI Market-SOC (M-SOC) or establish an integrated SOC feeding telemetry in real time."),
            ("Clause 2(a)", "All critical trading and clearing assets shall be classified in an enterprise asset inventory updated within 24 hours of any infrastructure change."),
            ("Clause 2(b)", "Critical vulnerabilities identified on trading gateways must be remediated within 7 days, and high-severity vulnerabilities within 30 days."),
            ("Clause 2(c)", "Regulated Entities shall deploy Web Application Firewalls (WAF) and DDoS mitigation controls in front of all investor-facing portals and order-routing APIs."),
            ("Clause 3(a)", "Mutual TLS (mTLS) and OAuth2 token binding shall be enforced for all institutional algorithmic trading APIs and broker-to-exchange links."),
            ("Clause 3(b)", "Multi-factor authentication (MFA) must be enforced for all remote administrative logins, cloud consoles, and investor trading portals."),
            ("Clause 3(c)", "Privileged access sessions to order-matching engines and client demat databases shall be recorded and retained for 180 days."),
            ("Clause 4(a)", "Vulnerability Assessment and Penetration Testing (VAPT) of all critical systems must be conducted semi-annually by CERT-In empaneled assessors."),
            ("Clause 4(b)", "Any high or critical finding discovered during VAPT shall be closed within 30 days and re-tested prior to production release."),
            ("Clause 4(c)", "Software Bill of Materials (SBOM) generation and automated dependency vulnerability scanning must be integrated into every CI/CD release pipeline for trading software."),
            ("Clause 5(a)", "Regulated Entities shall report any cyber incident affecting trading availability or investor data confidentiality to SEBI and CERT-In within 6 hours."),
            ("Clause 5(b)", "Forensic root cause analysis reports for severe market disruptions must be submitted to SEBI within 15 days of incident resolution."),
            ("Clause 6(a)", "All sensitive investor KYC and demat holding data shall be encrypted at rest using AES-256 and in transit using TLS 1.2 or TLS 1.3."),
            ("Clause 6(b)", "Data Loss Prevention (DLP) controls must monitor and block unauthorized bulk export of client demat and order book records."),
            ("Clause 7(a)", "Regulated Entities shall conduct live unannounced Disaster Recovery (DR) drills from the primary site to the DR site every quarter."),
            ("Clause 7(b)", "Critical trading databases must maintain immutable daily backups with Recovery Point Objective (RPO) not exceeding 15 minutes."),
            ("Clause 8(a)", "All API endpoints exposed to fintech partners shall undergo quarterly automated security fuzzing and rate-limit validation."),
            ("Clause 8(b)", "Regulated Entities shall maintain a Cyber Crisis Management Plan (CCMP) reviewed and approved by the Board annually."),
            ("Clause 9(a)", "Dark-web threat intelligence monitoring must continuously scan for leaked employee credentials and impersonating brokerage domains."),
            ("Clause 9(b)", "User access entitlements across clearing and settlement systems shall undergo quarterly manager recertification."),
            ("Clause 9(c)", "Regulated Entities shall not deploy unvetted open-source AI coding assistants with access to proprietary trading algorithms or live client PII."),
        ],
    },
    {
        "filename": "dpdp_consent_breach_rules_2025.pdf",
        "regulator": "DPDP",
        "circular_no": "MeitY/DPDP/RULES/2025/04",
        "title": "Digital Personal Data Protection Rules on Verifiable Consent, Breach Intimation, and Principal Rights",
        "issue_date": "2026-09-20",
        "effective_date": "2026-11-20",
        "preamble": (
            "Ministry of Electronics and Information Technology notifies operational compliance standards for Significant Data Fiduciaries "
            "and Data Fiduciaries under the Digital Personal Data Protection Act."
        ),
        "clauses": [
            ("4.1", "A Data Fiduciary shall present a clear, standalone, itemized notice in English or any Eighth Schedule language before seeking consent from a Data Principal."),
            ("4.2", "Consent collected from a Data Principal must be free, specific, informed, unconditional, and unambiguous with an affirmative opt-in action."),
            ("4.3", "Data Fiduciaries shall not bundle consent for unrelated marketing or profiling purposes with consent strictly necessary for service delivery."),
            ("4.4", "Every Data Fiduciary must provide a Consent Manager or self-service preference interface enabling withdrawal of consent with ease comparable to giving consent."),
            ("4.5", "Upon receipt of consent withdrawal, the Data Fiduciary shall cease processing the relevant personal data and propagate revocation to Data Processors within 24 hours."),
            ("5.1", "Before processing personal data of a child under 18 years, the Data Fiduciary shall obtain verifiable consent of the parent or lawful guardian using government-issued or DigiLocker tokens."),
            ("5.2", "Data Fiduciaries shall not undertake tracking, behavioral monitoring, or targeted advertising directed at children."),
            ("6.1", "On becoming aware of any personal data breach, the Data Fiduciary shall intimate the Data Protection Board and every affected Data Principal without delay and within 72 hours."),
            ("6.2", "The breach intimation to affected Data Principals must describe the nature of the breach, likely consequences, mitigation measures taken, and DPO contact details."),
            ("6.3", "Data Fiduciaries shall retain logs of all personal data breaches and forensic investigation artifacts for a minimum of 1 year."),
            ("7.1", "Data Principals shall have the right to obtain a summary of personal data processed and identities of all Data Processors within 30 days of request."),
            ("7.2", "Requests for correction, completion, updating, or erasure of personal data must be acknowledged within 48 hours and executed within 30 days."),
            ("7.3", "A Data Fiduciary shall erase personal data as soon as it is reasonable to assume the specified purpose is no longer being served, unless retention is mandated by law."),
            ("8.1", "Prior to erasure due to user inactivity, the Data Fiduciary must notify the Data Principal at least 48 hours before scheduled deletion."),
            ("8.2", "Significant Data Fiduciaries shall appoint a Data Protection Officer (DPO) based in India who reports directly to the Board of Directors."),
            ("8.3", "Significant Data Fiduciaries must conduct an independent Data Protection Impact Assessment (DPIA) and algorithmic fairness audit every 12 months."),
            ("9.1", "All personal data stored or transmitted by Data Fiduciaries shall be protected using reasonable security safeguards including AES-256 encryption and strict access controls."),
            ("9.2", "Data Fiduciaries shall maintain immutable audit logs of every access, modification, and export of personal data for at least 180 days."),
            ("9.3", "Cross-border transfers of personal data shall not be made to jurisdictions restricted by Central Government notification."),
            ("9.4", "Automated database activity monitoring must alert the DPO and SOC on bulk extraction of personal data exceeding 5,000 records."),
            ("10.1", "Data Fiduciaries shall publish grievance redressal officer contact details prominently on all websites and mobile applications."),
            ("10.2", "Customer grievances relating to personal data rights must be resolved within 7 working days from the date of receipt."),
        ],
    },
    {
        "filename": "irdai_outsourcing_guidelines_2025.pdf",
        "regulator": "IRDAI",
        "circular_no": "IRDAI/REG/OUT/2025/019",
        "title": "Master Circular on Outsourcing of Activities and Cloud Governance for Insurers",
        "issue_date": "2026-11-01",
        "effective_date": "2026-12-20",
        "preamble": (
            "Insurance Regulatory and Development Authority of India issues revised binding guidelines governing material outsourcing, "
            "cloud service providers, and third-party risk management for all registered insurers."
        ),
        "clauses": [
            ("Para 1.1", "Every insurer shall formulate a Board-approved Outsourcing Policy defining materiality thresholds, due diligence criteria, and exit strategies."),
            ("Para 1.2", "Insurers shall not outsource core insurance functions including underwriting policy approval, investment management, and claims settlement authority."),
            ("Para 2.1", "Prior to onboarding any material outsourcing service provider, the insurer must complete documented financial, operational, and cybersecurity due diligence."),
            ("Para 2.2", "All material outsourcing contracts shall include explicit right-to-audit clauses empowering both the insurer and IRDAI to inspect vendor premises and systems."),
            ("Para 2.3", "Contracts with material vendors must prohibit sub-contracting of critical activities without prior written approval from the insurer."),
            ("Para 2.4", "Outsourced service providers shall be contractually bound to notify the insurer of any data breach or service outage within 4 hours of occurrence."),
            ("Para 3.1", "Insurers must maintain an up-to-date centralized Outsourcing Register detailing vendor criticality, data residency, and sub-processors, submitted to IRDAI annually."),
            ("Para 3.2", "All policyholder personal and health data hosted by cloud service providers shall reside exclusively within data centers located in India."),
            ("Para 3.3", "Encryption keys used to protect policyholder data in third-party cloud environments must be managed exclusively by the insurer (BYOK/HYOK)."),
            ("Para 4.1", "Material outsourcing vendors shall undergo an independent annual SOC 2 Type II or ISO 27001 security audit reviewed by the insurer CISO."),
            ("Para 4.2", "Insurers must continuously monitor the external cyber security posture and financial health of Tier-1 outsourcing vendors."),
            ("Para 4.3", "Where a vendor experiences a material control failure, the insurer shall require remediation within 30 days or invoke contingency transition."),
            ("Para 5.1", "Insurers shall establish and test documented exit and transition plans for every critical cloud and IT outsourcing arrangement at least annually."),
            ("Para 5.2", "Vendor exit plans must ensure retrieval and cryptographic erasure of all policyholder data from vendor storage within 30 days of contract termination."),
            ("Para 6.1", "Insurers shall assess vendor concentration risk annually and avoid single-provider dependency exceeding 40 percent of critical policy administration workloads."),
            ("Para 6.2", "Business continuity and disaster recovery drills involving critical third-party claims and policy administration vendors must be conducted semi-annually."),
            ("Para 7.1", "Access granted to third-party vendor personnel into insurer networks shall enforce zero-trust MFA, time-bound PAM sessions, and full session recording."),
            ("Para 7.2", "Vendor personnel accounts must be automatically revoked within 4 hours of project offboarding or contract expiry."),
            ("Para 8.1", "The Risk Management Committee of the Board shall review a consolidated outsourcing risk and SLA performance report every quarter."),
            ("Para 8.2", "Insurers shall report any termination of a material outsourcing contract due to security or compliance failure to IRDAI within 7 days."),
            ("Para 8.3", "All third-party APIs integrated into policy issuance or claims portals must pass automated schema validation and penetration testing prior to go-live."),
        ],
    },
]


def wrap_text(text: str, max_chars: int = 92) -> list[str]:
    words = text.split()
    lines, current = [], []
    for w in words:
        if sum(len(x) + 1 for x in current) + len(w) > max_chars:
            lines.append(" ".join(current))
            current = [w]
        else:
            current.append(w)
    if current:
        lines.append(" ".join(current))
    return lines


def build_pdf(circular: dict, out_dir: Path) -> Path:
    out_path = out_dir / circular["filename"]
    c = canvas.Canvas(str(out_path), pagesize=A4)
    width, height = A4
    margin_x = 20 * mm
    y = height - 22 * mm
    page_no = 1

    def draw_header():
        c.setFont("Helvetica-Bold", 12)
        c.drawString(margin_x, y, f"{circular['regulator']} | {circular['circular_no']}")
        c.setFont("Helvetica", 9)
        c.drawRightString(width - margin_x, y, f"Issue Date: {circular['issue_date']} | Effective: {circular['effective_date']}")

    draw_header()
    y -= 8 * mm
    c.setFont("Helvetica-Bold", 11)
    for line in wrap_text(circular["title"], 82):
        c.drawString(margin_x, y, line)
        y -= 5.5 * mm

    y -= 2 * mm
    c.setFont("Helvetica-Oblique", 9.5)
    for line in wrap_text(circular["preamble"], 95):
        c.drawString(margin_x, y, line)
        y -= 4.8 * mm

    y -= 4 * mm
    c.line(margin_x, y, width - margin_x, y)
    y -= 7 * mm

    for ref, body in circular["clauses"]:
        wrapped = wrap_text(f"{ref}: {body}", 90)
        needed = len(wrapped) * 5 * mm + 4 * mm
        if y - needed < 20 * mm:
            c.setFont("Helvetica", 8)
            c.drawRightString(width - margin_x, 12 * mm, f"Page {page_no}")
            c.showPage()
            page_no += 1
            y = height - 22 * mm
            c.setFont("Helvetica", 8.5)
            c.drawString(margin_x, height - 14 * mm, f"{circular['circular_no']} (contd.)")

        c.setFont("Helvetica-Bold", 10)
        first_line = wrapped[0]
        c.drawString(margin_x, y, first_line)
        y -= 5 * mm
        c.setFont("Helvetica", 10)
        for cont in wrapped[1:]:
            c.drawString(margin_x + 4 * mm, y, cont)
            y -= 5 * mm
        y -= 3.5 * mm

    c.setFont("Helvetica", 8)
    c.drawRightString(width - margin_x, 12 * mm, f"Page {page_no}")
    c.save()
    return out_path


def main():
    samples_dir = Path(__file__).resolve().parent.parent / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    for circ in CIRCULARS:
        path = build_pdf(circ, samples_dir)
        print(f"Generated {path.name} ({len(circ['clauses'])} clauses)")


if __name__ == "__main__":
    main()
