from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def attendance_days(person, month):
    """Use the child's dated days when supplied, otherwise the annual schedule."""
    name = "childcare_attending_days_per_month"
    annual = person(name, month.this_year)
    # Core stores a monthly entry for this yearly input under the year
    # starting that month. January already shares the calendar-year key.
    dated = month.start.period(YEAR)
    if dated == month.this_year or not has_input_for_period(
        person.simulation, name, dated
    ):
        return annual
    days = person(name, dated)
    # A blank is -0.0. A reported zero cancels care for this month.
    return where((days == 0) & np.signbit(days), annual, days)


class ok_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Oklahoma Child Care Subsidy benefit amount"
    definition_period = MONTH
    defined_for = "ok_ccs_eligible"
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4.pdf#page=1",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4-b.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # OKDHS pays the provider a daily rate for each day of care, capped at
        # the family's child care charges, and the family pays the family
        # share copayment directly to the provider (Appendix C-4). The expense
        # cap pools the per-child maximum rates across the unit (the IN / RI /
        # MA / ND convention), because billed expenses are a single SPM-unit
        # input. Blended and weekly unit types, special needs add-on rates,
        # non-traditional hours payments, the Child Welfare $5 per day add-on,
        # Community Hope Center rates, and absent day payments are not
        # modeled.
        person = spm_unit.members
        daily_rate = person("ok_ccs_daily_rate", period)
        days = attendance_days(person, period)
        maximum_monthly_rate = spm_unit.sum(daily_rate * days)
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_payment = min_(pre_subsidy_childcare_expenses, maximum_monthly_rate)
        copay = spm_unit("ok_ccs_copay", period)
        return max_(capped_payment - copay, 0)
