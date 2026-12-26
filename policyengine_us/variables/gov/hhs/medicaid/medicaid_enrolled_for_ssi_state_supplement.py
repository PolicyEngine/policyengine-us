from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class medicaid_enrolled_for_ssi_state_supplement(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid enrollment for SSI state supplement eligibility"
    definition_period = YEAR
    reference = (
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf#page=2",
        "https://www.in.gov/fssa/ddars/bba/provider-resources/residential-care-assistance-program/",
        "https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2",
        "https://www.ecfr.gov/current/title-42/section-435.554",
    )
    documentation = (
        "Medicaid enrollment condition for SSI/aged/blind/disabled state "
        "supplement candidates that require Medicaid enrollment. "
        "Uses supplied enrollment or the supplied SNAP/TANF community "
        "engagement exclusion when available. Otherwise it calculates "
        "enrollment without the exclusion to avoid the dependency on SNAP. "
        "Before the nationwide start of the requirement, people whose SPM "
        "unit's January SNAP is entered keep their ordinary enrollment. "
        "SSI-recipient Medicaid coverage and RCAP age, blindness, and "
        "disability exemptions do not rely on that exclusion. Other "
        "consumers must use medicaid_enrolled, which retains the exclusion."
    )

    def formula(person, period, parameters):
        # Nebraska, Montana and Iowa apply the community engagement requirement
        # to some applications and renewals in 2026, before the nationwide
        # start. is_medicaid_eligible then reads the requirement, and with it
        # SNAP, for everyone in the simulation, in every state.
        if not person("is_medicaid_work_requirement_in_effect", period).any():
            return person("medicaid_enrolled", period)

        simulation = person.simulation
        holder = simulation.get_holder("medicaid_enrolled")
        branch_name = simulation.branch_name
        if period in holder.get_input_periods(branch_name):
            return holder.get_array(period, branch_name)

        # A supplied exclusion breaks the dependency on SNAP, so use ordinary
        # enrollment whether or not it was calculated first.
        pass_through = "medicaid_community_engagement_pass_through_eligible"
        january = period.first_month
        if january in simulation.get_holder(pass_through).get_input_periods(
            branch_name
        ):
            return person("medicaid_enrolled", period)

        # SNAP counts these supplements as income. Calculate Medicaid without
        # the SNAP/TANF exclusion to avoid recursing into SNAP.
        branch_name = f"{simulation.branch_name}_ssi_state_supplement_medicaid_{period}"
        with temporary_override_branch(
            simulation,
            branch_name,
            period,
            {pass_through: (january, np.zeros(person.count, dtype=bool))},
        ) as branch:
            enrolled = branch.calculate("medicaid_enrolled", period)

        # Before the nationwide start, an entered January SNAP amount breaks
        # the dependency too. Core then stores an amount for every SPM unit,
        # zero for those that entered none, so ordinary enrollment can be
        # calculated for everyone. Use it only where the person's own SPM unit
        # entered SNAP, so one household's entry leaves the others as they are.
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        if p.applies or not has_input_for_period(simulation, "snap", january):
            return enrolled
        spm_unit = simulation.populations["spm_unit"]
        _, entered = reported_amount(spm_unit, "snap", january)
        return where(
            spm_unit.project(entered),
            person("medicaid_enrolled", period),
            enrolled,
        )
