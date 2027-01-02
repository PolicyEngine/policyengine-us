from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


class ky_ssp_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # Volume IVA MS 2180 C, 2410 A.1.b.ii and 2450 B.4, C.7–C.8.
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=171",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=183",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=188",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=187",
    )
    documentation = (
        "Kentucky counts wages before payroll deductions under Volume IVA "
        "MS 2180 C and 2410 A.1.b.ii. 921 KAR 2:015 section 8(1) incorporates "
        "medically needy policy. Volume IVA MS 2450 B.4 measures business "
        "profit; C.7 lists allowable deductions; C.8(b) forbids transferring "
        "a loss between businesses. PolicyEngine floors each "
        "business at zero, so its loss reduces neither another business's "
        "profit nor wages or a spouse's earnings. This departs from SSI's "
        "loss offsets under POMS SI 00820.210 A.2 and B.2.b-c. Inputs may "
        "already aggregate multiple businesses; their separate profits and "
        "Kentucky-specific expense adjustments are not exposed."
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.income.sources.self_employment
        year = period.this_year
        wages = max_(person("employment_income", year), 0)
        # Volume IVA MS 2450 B.4, C.7–C.8 (pp. 187–188). Count profit,
        # without transferring losses to other businesses or other income.
        earned = wages
        has_business = person.filled_array(False)
        for source in sources:
            income = person(source, year)
            has_business = has_business | (income != 0)
            earned = earned + max_(income, 0)
        supplied = annual_input(person, period, "ssi_earned_income")
        if supplied is not None:
            # A total entered for a person without these sources stands.
            blank = (person("employment_income", year) == 0) & ~has_business
            earned = where(blank, max_(supplied, 0), earned)
        # Count pay when received. A monthly input fills unrelated people
        # with zeros, so reconcile each person's schedule to their own wages.
        # An SSI total cannot separate wages from business gains and losses.
        # Core stores month selectors on this yearly variable as years
        # starting in those months. January alone is an annual input.
        total = 0
        pay = 0
        for month in year.get_subperiods(MONTH)[1:]:
            entry = monthly_input(person, month, "ssi_earned_income")
            if entry is None:
                entry = monthly_input(
                    person, month.start.period(YEAR), "ssi_earned_income"
                )
            if entry is not None:
                total = total + max_(entry, 0)
                if month == period:
                    pay = max_(entry, 0)
        if supplied is not None:
            january = where(
                round_to_cents(total) == round_to_cents(earned), 0, max_(supplied, 0)
            )
            if period.start.month == 1:
                pay = january
            total = where(total > 0, total + january, 0)
        scheduled = (
            (total > 0)
            & ~has_business
            & ((earned == 0) | (round_to_cents(total) == round_to_cents(earned)))
        )
        return where(scheduled, pay, earned / MONTHS_IN_YEAR)
