from policyengine_us.model_api import *


class md_medicaid_ltss_income_made_available_to_spouse(Variable):
    value_type = float
    entity = Person
    label = "Maryland institutionalized spouse income actually made available to community spouse"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly income of the Maryland institutionalized spouse actually "
        "made available to (or for the benefit of) the community spouse "
        "under 42 U.S.C. § 1396r-5(d)(1)(B), COMAR 10.09.24.10-1C(3)(b), "
        "and Maryland Medicaid Manual § 1000.1(i). Caps the Community Spouse "
        "Monthly Income Allowance (CSMA) deducted in Maryland's COMAR "
        "10.09.24.10D available-income test. Defaults to 0 (failing closed "
        "when no income is made available to the community spouse) and "
        "resets to 0 in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#d_1_B",
        "https://dsd.maryland.gov/regulations/Pages/10.09.24.10-1.aspx",
        "https://health.maryland.gov/mmcp/Medicaid%20Manual/Section%201000-Eligibility%20for%20Institutionalized%20Persons.Final%205-15-14.pdf#page=14",
    )

    def formula(person, period, parameters):
        return 0
