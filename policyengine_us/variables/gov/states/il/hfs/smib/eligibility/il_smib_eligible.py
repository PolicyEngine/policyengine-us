from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import cola_events


def _smib_msp_eligible(person, period, parameters):
    base_msp = person("msp_eligible", period)
    # 89 Ill. Adm. Code 120.73(d) runs through the month after the
    # guideline announcement. The model dates the new guidelines to January.
    if period.start.month > 2:
        return base_msp

    year = period.this_year
    in_il = person.household("state_code", year) == StateCode.IL
    current = person("social_security", year)
    if not (in_il & (current > 0)).any():
        return base_msp

    # Only identify a COLA when the two annual benefit levels match
    # the statutory increase after rounding down to whole monthly dollars.
    previous = person("social_security", year.last_year).astype(float)
    if not (in_il & (previous > 0)).any():
        return base_msp

    events = [
        event
        for event in cola_events(parameters, year.start.year)
        if event["payment_year"] == year.start.year
    ]
    if not events:
        return base_msp
    rate = events[-1]["rate"]
    # Add the increment separately so that rounding 1 + rate in binary
    # cannot push an exact dollar below the floor.
    monthly = previous / MONTHS_IN_YEAR
    adjusted = np.floor(monthly + monthly * rate) * MONTHS_IN_YEAR
    cola = where(
        in_il & (previous > 0) & (current == adjusted),
        max_(current - previous, 0),
        0,
    )
    if not cola.any():
        return base_msp

    # Reuse the MSP spouse and income tests with the increase removed
    # before exclusions. Only SLIB and QI-1 use this adjusted income;
    # OR with base_msp so excluding the COLA never revokes eligibility
    # across the 100% FPL QMB/SLIB boundary.
    simulation = person.simulation
    name = f"{simulation.branch_name}_il_smib_{period}"
    try:
        branch = get_override_branch(
            simulation,
            name,
            period,
            {
                "ssi_unearned_income": (
                    year,
                    max_(person("ssi_unearned_income", year) - cola, 0),
                ),
                "uncapped_ssi": person("uncapped_ssi", period),
                "is_medicaid_eligible": (year, person("is_medicaid_eligible", year)),
                "is_qmb_eligible": person("is_qmb_eligible", period),
            },
        )
        return base_msp | branch.calculate("msp_eligible", period)
    finally:
        simulation.branches.pop(name, None)


class il_smib_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois SMIB Buy-In Program eligible"
    definition_period = MONTH
    documentation = (
        "Eligible for Illinois Supplementary Medical Insurance Benefit "
        "(SMIB) Buy-In Program. The program pays Medicare Part B premiums "
        "for people who receive AABD or TANF cash assistance, receive SSI "
        "with full AABD Medicaid, or qualify as QMB, SLMB or QI under the "
        "Medicare Savings Program. For SLIB and QI-1, January and February "
        "exclude the Social Security COLA when consecutive years' benefits "
        "show the statutory increase."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001200D00700R.html",
        "https://www.ilga.gov/ftp/JCAR/AdminCode/089/089001200D00730R.html",
        "https://aspe.hhs.gov/poverty-guidelines/",
        "https://www.dhs.state.il.us/page.aspx?item=18685",
        "https://www.dhs.state.il.us/page.aspx?item=18693",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # Must be Medicare eligible (or meet other SMIB criteria)
        is_medicare = person("is_medicare_eligible", period.this_year)
        # Check categorical eligibility (AABD, TANF, SSI)
        categorical_eligible = person("il_smib_categorical_eligible", period)
        # 89 Ill. Adm. Code 120.70(b)(1)(D)-(F): QMB, SLIB (SLMB), QI-1.
        msp_eligible = _smib_msp_eligible(person, period, parameters)
        return is_medicare & (categorical_eligible | msp_eligible)
