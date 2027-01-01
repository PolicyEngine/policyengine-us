from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.eligibility.is_medicare_eligible import (
    medicare_before_age,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_ssi_recipient_for_medicaid import (
    receives_ssi_in_month,
)


class is_adult_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid adult non-financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.119",
        "https://uscode.house.gov/us/usc/t42/s1396a/#a-10-A-i-VIII",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1865-000-00/1865-020-00/",
    )

    def formula(person, period, parameters):
        ma = parameters(period).gov.hhs.medicaid.eligibility.categories.adult
        age = person("age", period)
        age_eligible = ma.age_range.calc(age)
        # 42 CFR 435.119(b)(3) excludes Medicare entitlement or enrollment.
        medicare_eligible = person("is_medicare_eligible", period)
        # 42 CFR 435.119(b)(4) excludes people otherwise eligible for and
        # enrolled in mandatory coverage. For SSI recipients the
        # SSI-recipient category captures this: automatically in Section
        # 1634 and SSI-criteria states (42 CFR 435.120), and through the
        # state's more restrictive criteria in Section 209(b) states
        # (42 CFR 435.121).
        ssi_mandatorily_covered = person("is_ssi_recipient_for_medicaid", period)
        # Some states bar SSI receipt from the adult group outright
        # (e.g., Missouri DSS Manual § 1865.020.00, "Not receiving SSI").
        # The categorical bar excludes even an SSI recipient who fails the
        # state's more restrictive 209(b) criteria and so has no
        # mandatory-coverage pathway, closing the residual adult-group
        # route that remains open in other 209(b) states.
        state = person.household("state_code_str", period)
        excludes_all_ssi = ma.excludes_ssi_recipients[state].astype(bool)
        receives_ssi = (person("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        ssi_excluded = ssi_mandatorily_covered | (excludes_all_ssi & receives_ssi)
        # 42 CFR 435.119(c): a parent or caretaker relative of a child under
        # the state's age limit needs the child to have coverage.
        meets_child_coverage = person(
            "meets_medicaid_adult_group_child_coverage_requirement", period
        )
        eligible = (
            age_eligible & ~medicare_eligible & ~ssi_excluded & meets_child_coverage
        )

        # 42 CFR 435.119(b) and 406.10(b)(1). A first-day birthday
        # moves attainment into the preceding month. Missing dates retain
        # the annual test. Disability and ESRD can bar earlier months too.
        birth = person("social_security_birth_month", period)
        first = person("social_security_birth_day", period) == 1
        attainment = birth - first
        min_age = parameters(period).gov.hhs.medicare.eligibility.min_age
        earlier = (
            (np.floor(age) == min_age)
            & (birth <= MONTHS_IN_YEAR)
            & (attainment > 1)
            & ma.age_range.calc(age - 1)
            & meets_child_coverage
        )
        if not earlier.any():
            return eligible
        earlier &= ~(
            medicare_eligible & medicare_before_age(person, period, parameters)
        )
        # A later SSI award cannot exclude the preceding adult months.
        covered = np.logical_or.reduce(
            [
                (month.start.month < attainment)
                & ~(ssi_excluded & receives_ssi_in_month(person, month))
                for month in period.get_subperiods(MONTH)
            ]
        )
        return eligible | (earlier & covered)
