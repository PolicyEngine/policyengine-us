from policyengine_us.model_api import *


class dc_disability_exclusion(Variable):
    value_type = float
    entity = Person
    label = "DC disability exclusion"
    unit = USD
    documentation = (
        "Form D-2440, for filers under 65 who retired on permanent and total "
        "disability. Married filers must file a joint return, so "
        "dc_taxable_income_indiv adds the exclusion back when spouses file "
        "separately on the same D.C. return. No input marks a filer who had "
        "reached their employer's retirement age by January 1, or who chose "
        "to treat the disability income as a pension."
    )
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.02#(a)(2)(M)",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-2440.pdf#page=1",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D-2440_Form_012626.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.income.disability_income_exclusion
        p_dc = parameters(
            period
        ).gov.states.dc.tax.income.subtractions.disability_exclusion
        tax_unit = person.tax_unit
        # Form D-2440 is one per return, with a column for you and one for
        # your spouse. A dependent's disability payments are on their own
        # return.
        filer = ~person("is_tax_unit_dependent", period)
        # "You were under the age of 65 on December 31" and "You retired on
        # disability and were permanently and totally disabled when you
        # retired".
        eligible = (
            filer
            & (person("age", period) < p_dc.age_limit)
            & person("retired_on_total_disability", period)
        )
        # "If you are married or registered domestic partners, you are filing
        # a joint return": no separate return, and no head of household return
        # by a spouse who is separated but still married.
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        separated = tax_unit.any(filer & person("is_separated", period))
        married_not_joint = (filing_status == status.SEPARATE) | (
            (filing_status != status.JOINT) & separated
        )
        disability_payments = person("total_disability_payments", period)
        # Up to $5,200 per disabled person.
        capped_disability_payments = eligible * min_(disability_payments, p.cap)
        # Line 4.
        total_capped_payments = tax_unit.sum(capped_disability_payments)
        # Lines 5 to 9.
        federal_agi = tax_unit("adjusted_gross_income", period)
        social_security_income = tax_unit("tax_unit_taxable_social_security", period)
        reduced_income = federal_agi - social_security_income - p.amount
        capped_reduced_income = max_(reduced_income, 0)
        # Line 10.
        exclusion = where(
            married_not_joint,
            0,
            max_(total_capped_payments - capped_reduced_income, 0),
        )
        # dc_taxable_income_joint sums every person, so each filer gets a
        # share of the return's exclusion in proportion to their payments.
        share = np.zeros_like(total_capped_payments)
        mask = total_capped_payments > 0
        share[mask] = capped_disability_payments[mask] / total_capped_payments[mask]
        return exclusion * share
