# Assessment mapping and critical discussion guide

This file links the prototype to the stated learning outcomes. It is a technical-project guide, not a substitute for the student's own critical literature review and referenced assessment report.

## LO1 – Theories explaining the rate of acceleration and implications of technological progress

The application is an example of converging digital technologies: lower-cost sensors generate telemetry, networked systems make it available, machine-learning methods identify patterns, and local/cloud computing makes analysis operationally useful.

A critical report could compare:

- **Moore's Law:** the historical observation that transistor density improved rapidly over several decades. It helps explain why sensing and computing became cheaper and more capable, but it is not a universal law of all technology and should not be applied mechanically to AI accuracy, energy savings or deployment speed.
- **Wright's Law / experience curves:** unit costs may fall as cumulative production and deployment increase. This can help explain scaling in sensors, batteries and computing infrastructure, although material constraints, supply chains, regulation and market concentration can interrupt cost reductions.
- **S-curves and diffusion of innovation:** technologies often move from experimentation through rapid adoption toward maturity. Adoption in universities may be slower than technical capability because of procurement, legacy building systems, skills, cybersecurity and institutional trust.
- **Accelerating returns / exponential-growth arguments:** digital technologies can reinforce one another, but extrapolating exponential trends indefinitely ignores physical limits, diminishing returns, energy use, data quality and social constraints.

Apply the theories to the prototype: cheaper sensors and computing can make granular monitoring feasible, but more data creates cybersecurity, privacy, interoperability and maintenance obligations. Automation can reduce routine work, while poor sensor calibration or an incorrect model can scale mistakes quickly. The key critical point is that technological capability does not automatically create sustainable or socially beneficial outcomes; governance, incentives and evaluation determine whether benefits are realised.

## LO2 – Cutting-edge technologies and future business landscape

Discuss the following technologies and compare alternatives rather than simply describing them:

| Technology | Opportunity for campus operators | Critical limitations / business implications |
|---|---|---|
| IoT sensors and smart meters | More granular visibility of energy, occupancy and equipment condition | Device maintenance, calibration, battery life, network security, interoperability and vendor lock-in |
| Machine learning for demand prediction | Better scheduling, load forecasting and fault prioritisation | Requires representative meter data, model monitoring, explainability and a baseline to prove value |
| Edge computing | Low-latency local response and continued operation during cloud/network outages | Gateway cost, patching, physical security and distributed fleet management |
| Cloud analytics | Centralised multi-building data, remote access and scalable storage | Recurring costs, data residency, availability, shared-responsibility security and provider dependency |
| Digital twins / building-management integration | Scenario testing and coordinated optimisation across building systems | High integration and data-modelling costs; digital twin quality depends on accurate live data |
| Demand response and flexibility | Shift flexible loads to reduce peak demand and support grid flexibility | Comfort, operational constraints, tariffs and availability of flexibility markets |

Business implications include energy-service contracts, facilities-management analytics, demand-response services and new skills in data engineering, cybersecurity and model governance. A business case should quantify capital expenditure, operating costs, integration, staff training, avoided energy use and measured payback. The prototype does not yet prove savings because it uses simulated data.

## LO3 – Ethics and regulation

Use a stakeholder analysis covering students, academic staff, facilities teams, university leadership, visitors, suppliers and energy providers.

Key questions:

- **Privacy and proportionality:** Is individual tracking necessary, or can anonymous room-level counts meet the energy objective? Occupancy patterns may reveal sensitive routines even where names are absent.
- **Transparency and consent:** People should be told what is collected, why, who receives it and how long it is retained. Consent is not automatically the correct lawful basis in an employment or education context; the controller must assess the appropriate basis and provide a transparent notice.
- **Purpose limitation:** Occupancy telemetry collected for energy optimisation should not silently become attendance, discipline or staff-performance monitoring.
- **Data minimisation and retention:** Collect only what is needed, aggregate early, restrict access and delete information when no longer required.
- **Security and ownership:** Define controller and processor roles, contracts, access rights, breach response, data portability and supplier responsibilities.
- **Bias and unequal effects:** A model may work less well for unusual schedules, rooms with special equipment or buildings with different thermal characteristics. Evaluate performance across building types and seasons.
- **Responsible automation:** Incorrect actions can cause discomfort or affect safety. Keep human approval for consequential changes, provide override controls and log decisions.
- **Environmental trade-offs:** Sensors, gateways, networks and model training also consume energy and create electronic waste. The net environmental benefit should be measured rather than assumed.

The application illustrates privacy-by-design by retaining aggregate campus snapshots rather than individual movement histories. This is a prototype control, not proof of legal compliance. A real deployment needs an appropriate lawful basis, a privacy notice, a retention schedule, a security assessment and a DPIA where processing is likely to create high risk.

## LO4 – Functional prototype

Implemented evidence in this repository:

- Building simulation with seven spaces, occupancy, motion, temperature, lighting, HVAC and fault events.
- Automatic lighting and ECO heating rules with manual administrator controls.
- Temperature stream/replay, comfort alerts, Z-score anomaly detection and Holt trend estimates.
- Campus-wide dashboard with energy, occupancy, temperature, device and operational alert indicators.
- Random Forest electricity-demand estimation with held-out synthetic metrics, comparison against linear-regression and mean baselines, feature importance and a robust demand-anomaly check.
- Advisory energy recommendations with human review.
- Local SQLite edge-gateway demonstration with aggregate telemetry, export, retention and deletion.
- Optional MQTT adapter with payload validation and TLS support for a separately configured broker.
- Optional HTTPS cloud-forwarding adapter using bearer authentication and a strict aggregate-data allowlist.
- Privacy, consent, GDPR and responsible-automation explanation in the dashboard.
- Automated tests for core logic, analytics, model output and edge storage.

Be precise in the demonstration: default IoT readings are simulated, the AI model is trained on generated examples, and the edge database is local. MQTT and HTTPS cloud forwarding are optional integration adapters that require an external broker/API and credentials; they are not active in the default installation. The project does not include a provisioned cloud database or physical building-management system.

## Suggested evaluation evidence

1. Screenshots of each dashboard page.
2. Test output from `python -m pytest -q`.
3. A model evaluation table comparing Random Forest MAE with simple baselines on chronological real meter data (if available).
4. A short demonstration of capturing, exporting and deleting an edge snapshot.
5. A threat model and privacy impact assessment for a proposed real deployment.
6. A measured energy baseline and post-intervention comparison before claiming energy savings.

## Selected references for further reading

- Tabassi, E. (2023). *Artificial Intelligence Risk Management Framework (AI RMF 1.0).* NIST AI 100-1. https://doi.org/10.6028/NIST.AI.100-1
- Information Commissioner's Office. *Data protection by design.* https://ico.org.uk/for-organisations/advice-and-services/audits/data-protection-audit-framework/toolkits/artificial-intelligence/data-protection-by-design/
- Information Commissioner's Office. *Data protection impact assessments.* https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-impact-assessments/
- UK Government. *Energy digitalisation framework: a vision for a coordinated and connected energy system.* https://www.gov.uk/government/publications/energy-digitalisation-framework-a-vision-for-a-coordinated-and-connected-energy-system/energy-digitalisation-framework-a-vision-for-a-coordinated-and-connected-energy-system-accessible-webpage
- ISO/IEC 23894:2023. *Information technology — Artificial intelligence — Guidance on risk management.* https://www.iso.org/standard/77304.html

Check the current versions of legislation and regulatory guidance at the time of submission. This guide is educational material, not legal advice.
