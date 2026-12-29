from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_income_test,
)


class ny_qualifying_relative_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying relative for the New York dependent exemption"
    documentation = (
        "Whether a qualifying relative also meets the gross income test under "
        "the Internal Revenue Code New York applies. For taxable years before "
        "2022 New York leaves out federal amendments made after March 1, 2020 "
        "(Tax Law 607(a)), so the 2020 federal charitable deduction for "
        "non-itemizers does not lower the modified adjusted gross income that "
        "decides how much of the dependent's Social Security is taxable. The "
        "dependent's gross income, and so the exemption, can then differ from "
        "the federal result. In every other year this equals "
        "is_qualifying_relative_dependent."
    )
    definition_period = YEAR
    # A filer's dependent can live in another state, so this isn't limited to
    # people in New York. Its reader is limited to New York filers.
    reference = (
        # 616(a): an exemption for each IRC 151(c) deduction.
        "https://www.nysenate.gov/legislation/laws/TAX/616",
        # 607(a): amendments after March 1, 2020 do not apply before 2022.
        "https://www.nysenate.gov/legislation/laws/TAX/607",
        # 2020 IT-558 instructions, addition A-003.
        "https://www.tax.ny.gov/pdf/2020/inc/it558i_2020.pdf#page=2",
    )

    def formula(person, period, parameters):
        qualifying_relative = person("is_qualifying_relative_dependent", period)
        deduction = person("dependent_charitable_contributions_ald", period)
        irs = parameters(period).gov.irs
        if (
            not deduction.any()
            or "taxable_social_security" not in irs.gross_income.sources
        ):
            return qualifying_relative
        # The deduction reaches gross income only through IRC 86, so refigure
        # the taxable Social Security without it.
        modified_agi = person("dependent_taxable_ss_magi", period) + deduction
        taxable_social_security = dependent_taxable_social_security_amount(
            person, period, parameters, modified_agi
        )
        gross_income = (
            person("dependent_gross_income", period)
            - person("dependent_taxable_social_security", period)
            + taxable_social_security
        )
        return qualifying_relative & meets_qualifying_relative_income_test(
            person,
            period,
            parameters,
            gross_income,
            irs.income.exemption.amount,
            restore_gift=True,
        )
