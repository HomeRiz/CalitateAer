# Terms and Conditions of Use - RNMCA API

**Issued by:** Ministerul Mediului, Apelor și Pădurilor (MMAP) - Ministry of Environment, Waters and Forests of Romania  
**Applies to:** [calitateaer.ro](https://www.calitateaer.ro) and the RNMCA API  
**Original document (Romanian):** [Termeni și condiții de utilizare RNMCA API (PDF)](https://www.calitateaer.ro/export/sites/default/.galleries/Legislation/Termeni-si-conditii.pdf_2063068895.pdf)

> This document is an English-language summary and reflection of the original Romanian Terms and Conditions issued by MMAP. It is provided for transparency and informational purposes only. In case of any discrepancy, the original Romanian document is authoritative.

---

## I. Definitions

| Term | Definition |
|---|---|
| **Platform** | The website [www.calitateaer.ro](https://www.calitateaer.ro) and its associated applications |
| **Service** | Access to the public datasets available on the Platform through the API |
| **API** | Application Programming Interface that allows a Beneficiary to use the Service under these Terms |
| **Provider (Furnizor)** | Ministerul Mediului, Apelor și Pădurilor (MMAP) - [http://www.mmediu.ro](http://www.mmediu.ro) |
| **RNMCA** | Rețeaua Națională de Monitorizare a Calității Aerului - Romanian National Air Quality Monitoring Network |
| **Beneficiary** | A natural or legal person who holds an API account and accepts these Terms and Conditions |
| **Account** | An electronic registration allowing the Beneficiary to use the API |
| **Authentication Credentials** | A username and password allowing a Beneficiary to call API functions |

---

## II. General Provisions

1. The Platform makes air quality datasets from RNMCA monitoring stations publicly available, free of charge, on request, through the API.
2. The Service can only be accessed after registering and creating an Account on the Platform.
3. Registering on the Platform implies full acceptance by the Beneficiary of these Terms and Conditions.
4. API functions can only be accessed using Authentication Credentials (username and password).
5. An Account and credentials are obtained by submitting a request via the contact form at [www.calitateaer.ro](https://www.calitateaer.ro/public/webservice-page/), including:
   - Full name (for natural persons) or company name (for legal persons)
   - Personal numeric code (for natural persons) or company registration code
   - Email address
   - Reason for requesting API access
   - Which API module(s) are intended to be used
   - Preferred language for data delivery (Romanian or English)
   - Acceptance of these Terms and Conditions and the Privacy Policy
6. After the request is submitted, MMAP will review it and respond within **10 calendar days**. If approved, Authentication Credentials will be sent to the applicant by email.

---

## III. The Service

1. The Service includes:
   - Access to public datasets available on the Platform through the API
   - A licence to use the datasets as described in Section IV

2. Authentication Credentials are generated individually per Beneficiary. **Beneficiaries must not share their credentials with third parties.** Sharing credentials is a violation of these Terms and may result in the deletion of the Account and revocation of API access.

3. Each Beneficiary may hold only one Account and one set of credentials. Using another Beneficiary's credentials is not permitted.

4. Beneficiaries must not exceed the rate limits associated with their Account. Limits are communicated at the time credentials are issued and cover requests per second, per minute, per hour, and per day. Exceeding a limit results in temporary access suspension until the next time cycle. Persistent disregard for rate limits may result in temporary or permanent account suspension.

5. In the event of a Terms violation, the Provider reserves the right to deactivate or delete the Beneficiary's Account.

6. Beneficiaries are fully responsible for their use of the credentials and the data obtained through the API, including actions taken by persons who obtain access to the credentials as a result of the Beneficiary's negligence.

7. The Provider reserves the right to refuse access to data if there is reasonable cause to believe the Service would be used in a manner that violates the law, social principles, the purpose of the Platform, or the interests of the Provider.

---

## IV. Licences and Data Access

1. The Provider grants the Beneficiary a **non-exclusive, geographically unlimited licence** to use the Service.
2. Beneficiaries may use the public datasets obtained through the API without geographic restriction, for **any commercial or non-commercial activity**.
3. **The data is informational and unofficial in nature.** The official version of any data can only be obtained directly from the Provider.
4. Beneficiaries may make the data available to third parties, free of charge or for a fee.

---

## V. Use of RNMCA Data

Any party using RNMCA data must present it reliably and is specifically required to:

- Clearly and unambiguously indicate to all users that:
  - The **source of the data is RNMCA**
  - The data was **obtained free of charge through the API**
  - The data is **informational and unofficial**
- Provide the **exact measurement time** for all values used
- **Not modify the presented data**; any processing applied must be described intelligibly
- Clearly indicate the **air quality scale** used for determining air quality levels
- Ensure the information is **not distorted or presented in a misleading manner**

---

## VI. Final Provisions

1. If any provision of these Terms is found to be void, ineffective, illegal, or unenforceable (in whole or in part), this shall not affect the validity of the remaining provisions.
2. Changes to the Provider's name or changes arising from legislative amendments that do not affect the nature, method, or quality of the Service shall not affect the validity of these Terms.
3. The Provider reserves the right to **amend these Terms and Conditions**, with notification to Beneficiaries by email.
4. The Provider reserves the right to modify the Beneficiary's Account or the API's functions and data structures as needed, with notification by email.
5. The Provider ensures Platform maintenance to improve public access to air quality information. The primary aim is for information and materials to be up-to-date and accurate. Reported non-conformities will be addressed with due diligence.
6. Materials on this site are not guaranteed to be absolutely comprehensive, complete, accurate, or current, and may contain links to external websites outside the control or responsibility of the Romanian Government or any person acting on its behalf.
7. The Provider aims to minimise interruptions caused by technical errors. However, some data or information may have been created or structured in formats that could produce errors, and the Provider **does not guarantee uninterrupted or error-free service**. The Provider does not accept liability for problems encountered as a result of using this site.

---

## Applicability to This Integration

The CalitateAer Home Assistant integration accesses the RNMCA API on behalf of the individual user using their own personal credentials. Users of this integration are personally responsible for:

- Complying with these Terms and Conditions in full
- Keeping their credentials private
- Not exceeding API rate limits
- Correctly attributing data as informational, unofficial, and sourced from RNMCA whenever that data is displayed or shared
- Understanding that this integration is not affiliated with, endorsed by, or officially connected to MMAP or RNMCA

### How the integration meets Section V

| Requirement | How it is met |
|---|---|
| Source is RNMCA, obtained free of charge through the API, informative and unofficial | Every sensor carries an `attribution` attribute with all three statements, in the configured language; the warning map card shows the same text |
| Exact measurement time | Station sensors expose `measurement_time`; the national stations sensor and the map card show the time of the newest measurement |
| Data not modified; processing described | Station sensors show the value RNMCA publishes, only rounded for display. Area estimates, warnings and arrival times are the integration's own processing, described in the README (*Early-warning system*, *Legal and Data Notes*) and in API.md (area estimate calculation) |
| Air quality scale stated | The README explains the RNMCA 1 to 6 index and the limits behind every warning, with their sources |
| Not misleading | Warnings are labelled as the integration's estimates, not RNMCA or official warnings |

The terms license the **data** only. They grant no right to RNMCA's or the Ministry's name, logo or emblem, so the integration uses its own icon and names RNMCA only as the data source.

---

*Original Romanian document: [Termeni și condiții de utilizare RNMCA API (PDF)](https://www.calitateaer.ro/export/sites/default/.galleries/Legislation/Termeni-si-conditii.pdf_2063068895.pdf)*
