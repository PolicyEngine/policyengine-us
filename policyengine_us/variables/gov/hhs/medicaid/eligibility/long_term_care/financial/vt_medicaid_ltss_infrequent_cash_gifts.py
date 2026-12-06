from policyengine_us.model_api import *


class vt_medicaid_ltss_infrequent_cash_gifts(Variable):
    value_type = float
    entity = Person
    label = "Vermont Medicaid LTSS infrequent or irregular cash gifts"
    documentation = (
        "Monthly cash contributions or gifts received infrequently or "
        "irregularly that are included in gross unearned income for a Vermont "
        "Medicaid LTSS applicant. Under CMS-approved SPA VT-24-0010 (p. 52, "
        "42 U.S.C. § 1396a(r)(2)), Vermont excludes infrequent or irregular "
        "cash gifts in full without the federal $60 quarterly cap, whereas "
        "other infrequent or irregular unearned income (such as royalties) "
        "remains subject to the federal $60 quarterly cap under HBEE § 29.13 "
        "and 20 C.F.R. § 416.1124(c)(6)."
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/VT-24-0010.pdf#page=52",
        "https://humanservices.vermont.gov/sites/ahsnew/files/documents/HBEE-Part-5-Financial-Methodologies.pdf#page=48",
    )

    def formula(person, period, parameters):
        # Prevent one-time monthly cash gifts from carrying forward into later months.
        return 0
