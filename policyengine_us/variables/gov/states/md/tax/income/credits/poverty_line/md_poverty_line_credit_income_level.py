from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_gross_income_amount,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    entered_care_benefits,
    meets_qualifying_relative_income_test,
)


def _earns_too_much(person, period, parameters):
    """Identify entered dependents who fail IRC § 152(d)(1)(B).

    The income limit does not apply to qualifying children. Keep possible
    students aged 19–23 and people with either disability flag.
    """
    p = parameters(period).gov.irs
    gross = person("dependent_gross_income", period)
    supplied = reported(person, "dependent_gross_income", period)
    # One supplied total suppresses the formula and the separate care
    # benefit addition for everyone. Restore both only for blank rows.
    if supplied.any() and not supplied.all():
        computed = dependent_gross_income_amount(
            person,
            period,
            parameters,
            person("dependent_taxable_social_security", period),
        )
        gross = where(
            supplied,
            gross,
            computed + entered_care_benefits(person, period, parameters),
        )
    below_limit = meets_qualifying_relative_income_test(
        person,
        period,
        parameters,
        gross,
        p.income.exemption.amount,
    )
    age = person("age", period)
    ages = p.dependent.ineligible_age
    # A different person's answer can fill a missing school entry with False.
    answers = entered_values(person, "is_full_time_student", period)
    student = person("is_full_time_student", period)
    if answers is not None:
        student = student | np.array([answer is None for answer in answers])
    possible_child = (age < ages.non_student) | ((age < ages.student) & student)
    disabled = person("is_permanently_and_totally_disabled", period) | person(
        "is_disabled", period
    )
    return (
        person("is_tax_unit_dependent", period)
        & ~below_limit
        & ~possible_child
        & ~disabled
    )


class md_poverty_line_credit_income_level(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland poverty line credit applicable poverty income level"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-709&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-211&enactments=false",
        "https://www.law.cornell.edu/uscode/text/26/152",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=23",
    )

    def formula(tax_unit, period, parameters):
        # § 10-709(a)(2): the poverty income standard "that corresponds to the
        # number of exemptions which the individual is allowed and claims
        # under § 10-211(b)(1)". Each filer counts, but relatives count only
        # as dependents under IRC § 152. For a claimable filer, the Maryland
        # exemption count applies the claimant filing exception (§ 152(b)(1)).
        filer_is_dependent = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        exemptions = tax_unit("md_personal_exemptions_count", period)
        state_group = tax_unit.household("state_group_str", period)
        guideline = tax_unit("tax_unit_fpg", period)
        # The Maryland resident booklet documents this rule for tax year 2025.
        if period.start.year >= 2025:
            lost = tax_unit.sum(_earns_too_much(tax_unit.members, period, parameters))
            size = tax_unit("tax_unit_size", period)
            guideline = where(
                lost > 0, fpg(size - lost, state_group, period, parameters), guideline
            )
        return where(
            filer_is_dependent,
            fpg(exemptions, state_group, period, parameters),
            guideline,
        )
