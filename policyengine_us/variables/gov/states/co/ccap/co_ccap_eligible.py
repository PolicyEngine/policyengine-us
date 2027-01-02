from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


# First whole month under the August 14, 2023 edition of 8 CCR 1403-1.
CARE_CEILING_START = "2023-09"


def decision_reported(spm_unit, name, month, period):
    if str(period) < CARE_CEILING_START:
        return spm_unit.filled_array(True)
    return input_reported(spm_unit, name, month)


def input_reported(spm_unit, name, month):
    # Core stores a whole array when just one family enters a decision.
    # In a household situation, distinguish omitted rows from an explicit
    # denial (eligible defaults to false) or application (entry defaults to true).
    simulation = spm_unit.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    units = situation.get("spm_units", {})
    if not units or spm_unit.count % len(units):
        return spm_unit.filled_array(True)
    supplied = []
    for unit in units.values():
        dates = unit.get(name, {})
        if isinstance(dates, dict):
            keys = (str(month), month.start.year, str(month.start.year))
            supplied.append(any(dates.get(key) is not None for key in keys))
        else:
            supplied.append(dates is not None)
    # A simulation can also supply a complete array directly.
    if not any(supplied):
        return spm_unit.filled_array(True)
    return np.tile(supplied, spm_unit.count // len(units))


def application_open(spm_unit, period, authorized_care):
    # Core reads another family's application as this family's, too. Without an
    # entry of its own, a family with authorized care isn't an applicant.
    name = "co_ccap_is_in_entry_process"
    entry = spm_unit(name, period)
    # The child activity test starts in January 2020, before the care ceiling.
    if period.start.year < 2020 or not has_input_for_period(
        spm_unit.simulation, name, period
    ):
        return entry
    reported = input_reported(spm_unit, name, period)
    return where(reported, entry, ~authorized_care)


class co_ccap_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for Colorado Child Care Assistance Program"
    documentation = (
        "Report application and redetermination in their actual months. "
        "An earlier eligibility input can record a current authorization. "
        "A reported decision continues until the next review or eligibility input. "
        "An approval ends earlier in the first month with income above the "
        "redetermination limit. A successful application, review or approval "
        "can reopen the case. "
        "Once a family reports co_ccap_child_has_authorized_care for a month, that "
        "input tracks its case subject to the income ceiling from September 2023. "
        "A later month without authorized care is a "
        "new application, or a closed case if both review flags are false. "
        "Care reported after a month without it counts as a new authorization. "
        "An application or redetermination reported for a month before 2015 has no "
        "effect, because the income limits start in January 2015. Report an approval "
        "from before then as an eligibility input."
    )
    reference = (
        # 8 CCR 1403-1 3.114 and 3.125(Q), PDF pages 60-61, 90-91
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=60",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=90",
        # PDF pages 17, 19 and 31
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=17",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        entry = "co_ccap_is_in_entry_process"
        redetermination = "co_ccap_is_in_re_determination_process"
        authorization = "co_ccap_eligible"
        care = "co_ccap_child_has_authorized_care"
        simulation = spm_unit.simulation
        reported = {
            name: {
                month
                for month in simulation.get_holder(name).get_input_periods(
                    simulation.branch_name
                )
                if month.start <= period.start
                and has_input_for_period(simulation, name, month)
            }
            for name in (entry, redetermination, authorization, care)
        }
        in_re_determination_process = spm_unit(redetermination, period)
        authorized_care = spm_unit.any(spm_unit.members(care, period))
        in_entry_process = application_open(spm_unit, period, authorized_care)
        ongoing = ~(in_entry_process | in_re_determination_process) & authorized_care
        # With no review history, evaluate the household as a current applicant
        # unless a child has authorized care.
        current = (
            (in_entry_process & spm_unit("co_ccap_entry_eligible", period))
            | (
                in_re_determination_process
                & spm_unit("co_ccap_re_determination_eligible", period)
            )
            | ongoing
        )
        eligible = current
        has_decision = spm_unit.filled_array(False)
        decision_months = (
            reported[entry] | reported[redetermination] | reported[authorization]
        )
        reports_care = spm_unit.filled_array(False)
        income_closed = spm_unit.filled_array(False)
        first = min(decision_months | reported[care], default=period)
        later_months = (
            MONTHS_IN_YEAR * (period.start.year - first.start.year)
            + period.start.month
            - first.start.month
        )
        for month in [first.offset(n, MONTH) for n in range(later_months + 1)]:
            # Income above 85% of state median income ends an approval between
            # reviews (3.114(A)(1)). The limit has no value before the first
            # modeled year.
            month_care = spm_unit.filled_array(False)
            if month in reported[care]:
                month_care = spm_unit.any(spm_unit.members(care, month))
                reports_care = reports_care | month_care
            # A month without authorized care ends an income closure. Care
            # reported after it is a new authorization.
            income_closed = income_closed & month_care
            # 3.105.4(A)(1) in the August 14, 2023 edition, now 3.114(A)(1).
            # A schedule can be the only evidence of an open authorization.
            ceiling_applies = str(month) >= CARE_CEILING_START
            check_income = has_decision.any() or (ceiling_applies and month_care.any())
            if check_income and month.start.year >= FIRST_MODELED_YEAR:
                within_limit = spm_unit(
                    "co_ccap_re_determination_income_eligible", month
                )
                if ceiling_applies:
                    active = where(reports_care, month_care, has_decision & eligible)
                    income_closed = income_closed | (active & ~within_limit)
                eligible = where(has_decision, eligible & within_limit, eligible)
            if month not in decision_months:
                continue

            entered = spm_unit.filled_array(False)
            if month in reported[authorization]:
                entered = decision_reported(spm_unit, authorization, month, period)
                authorized = spm_unit(authorization, month) > 0
                income_closed = income_closed & ~authorized
                has_decision = has_decision | authorized
                eligible = where(entered & has_decision, authorized, eligible)
                if (
                    entered.all()
                    or month not in reported[entry] | reported[redetermination]
                ):
                    continue

            # Before the first modeled year there are no limits to decide an
            # application or redetermination with, so it leaves the case as it is.
            if month.start.year < FIRST_MODELED_YEAR:
                continue

            in_entry = month in reported[entry] and (
                spm_unit(entry, month)
                & decision_reported(spm_unit, entry, month, period)
            )
            in_redetermination = month in reported[redetermination] and spm_unit(
                redetermination, month
            )
            reviewed = (in_entry | in_redetermination) & ~entered
            decision = where(
                in_redetermination,
                spm_unit("co_ccap_re_determination_eligible", month),
                spm_unit("co_ccap_entry_eligible", month),
            )
            has_decision = has_decision | reviewed
            eligible = where(reviewed, decision, eligible)
            income_closed = income_closed & ~(reviewed & decision)

        # Current applications and reviews stand on their own. Continued
        # care cannot reopen a case when the ceiling later rises.
        return where(reports_care, current & ~(ongoing & income_closed), eligible)
