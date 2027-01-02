from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.usda.snap.eligibility.waiting_period.is_snap_alien_military_connected import (
    military_connected,
)


class nh_fanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF eligible"
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://www.govinfo.gov/content/pkg/FR-1997-08-26/html/97-22683.htm",
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        year = period.this_year
        person = spm_unit.members
        qualified = person("is_citizen_or_legal_immigrant", year)
        status = person("immigration_status", year)
        s = status.possible_values
        p = parameters(period).gov.hhs.tanf
        # 8 USC 1613(a)-(b). Keep the existing treatment of parole and T
        # categories, which do not distinguish all humanitarian exceptions.
        resident = status == s.LEGAL_PERMANENT_RESIDENT
        # The SNAP category includes Amerasians and former refugees, but
        # also groups that cannot be distinguished here. Keep their grant.
        subject_to_wait = (
            (resident & ~person("is_snap_lpr_in_waiting_period_exempt_category", year))
            | (status == s.CONDITIONAL_ENTRANT)
            | (status == s.QUALIFIED_BATTERED_NONCITIZEN)
        )
        waiting = person("years_since_us_entry", year) < p.five_year_bar_years
        barred = qualified & subject_to_wait & waiting
        if np.any(barred):
            # Section 1613(b)(2) uses the same military connection as SNAP.
            # One person's override must leave other families' service intact.
            name = "is_snap_alien_military_connected"
            connected = military_connected(person, year, parameters)
            entered = reported(person, name, year)
            if np.any(entered):
                connected = where(entered, person(name, year), connected)
            barred &= ~connected
            # Adjustment to permanent residence does not erase a prior
            # humanitarian admission. Inspect only supplied earlier years.
            for source in ("immigration_status", "immigration_status_str"):
                holder = person.simulation.get_holder(source)
                for prior in holder.get_input_periods(person.simulation.branch_name):
                    if prior.start < year.start:
                        earlier = person(source, prior)
                        exempt = (
                            np.isin(
                                earlier.decode_to_str(),
                                p.bar_exempt_immigration_statuses,
                            )
                            | (earlier == s.COFA_RESIDENT)
                            | (earlier == s.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
                        )
                        barred &= ~(resident & exempt)
        immigration_eligible = spm_unit.any(qualified & ~barred)
        income_eligible = spm_unit("nh_fanf_income_eligible", period)
        resources_eligible = spm_unit("nh_fanf_resources_eligible", period)
        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
