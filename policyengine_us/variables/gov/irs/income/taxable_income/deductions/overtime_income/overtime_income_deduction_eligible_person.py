from policyengine_us.model_api import *
from policyengine_us.tools.ssn_card_types import has_accepted_ssn_card_type


class overtime_income_deduction_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Person's overtime counts toward the overtime income deduction"
    documentation = "Whether the person is a filer (a tax unit member who is not a dependent) and has a Social Security number valid for the overtime income deduction, so that qualified overtime compensation the person receives counts toward the unit's deduction."
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s225/#d-1",
        "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf#page=106",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.overtime_income
        # 26 U.S.C. 225(d)(1) requires the SSN of the individual who received
        # the overtime, so on a joint return a spouse without overtime needs
        # none. Under 225(d)(2) it is an SSN as section 24(h)(7) defines it.
        has_ssn = has_accepted_ssn_card_type(person, period, p.eligible_ssn_card_type)
        # A dependent's overtime is the dependent's own income (26 U.S.C. 73(a)
        # for a child's services) and goes on the dependent's own return. This
        # matches irs_gross_income, which leaves dependents' income out of the
        # unit. An input dependent never counts, even where the head-or-spouse
        # inference has to pick one because no other adult is a filer.
        filer = ~person("is_tax_unit_dependent", period)
        return has_ssn & filer
