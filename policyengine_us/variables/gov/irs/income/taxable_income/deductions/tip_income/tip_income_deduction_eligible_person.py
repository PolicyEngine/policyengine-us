from policyengine_us.model_api import *


def has_eligible_tip_deduction_ssn(person, period, p):
    ssn_card_type = person("ssn_card_type", period).decode_to_str()
    return np.isin(ssn_card_type, p.eligible_ssn_card_type)


class tip_income_deduction_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Person's tips count toward the tip income deduction"
    documentation = "Whether the person is a filer (a tax unit member who is not a dependent) and has a Social Security number valid for the tip income deduction, so that qualified tips the person receives count toward the unit's deduction."
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101",
        "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf#page=101",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.tip_income
        # 26 U.S.C. 224(e)(1) requires the SSN of the individual who received
        # the tips, so on a joint return a spouse without tips needs none.
        eligible_ssn = has_eligible_tip_deduction_ssn(person, period, p)
        # A dependent's tips are the dependent's own income (26 U.S.C. 73(a)
        # for a child's services) and go on the dependent's own return. This
        # matches irs_gross_income, which leaves dependents' income out of the
        # unit. An input dependent never counts, even where the head-or-spouse
        # inference has to pick one because no other adult is a filer.
        filer = ~person("is_tax_unit_dependent", period)
        return eligible_ssn & filer
