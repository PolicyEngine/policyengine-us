from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import released


class or_erdc(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Oregon Employment Related Day Care benefit amount"
    documentation = (
        "Adds the payments of every application in the SPM unit. The other "
        "or_erdc variables for the unit cover the first application only."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075"
    )

    def formula(spm_unit, period, parameters):
        amount = spm_unit("or_erdc_group_benefit", period)
        person = spm_unit.members
        group = person("or_erdc_filing_group_id", period)
        first = person.spm_unit.min(where(group > 0, group, np.inf))
        remaining = group > first
        # Evaluate each additional application with the same formulas,
        # keeping its membership and cached calculations private to the copy.
        # Each copy is emptied after its turn. Otherwise core would keep all of
        # them, one a month for each further application, until the end.
        while remaining.any():
            next_group = person.spm_unit.min(where(remaining, group, np.inf))
            selected = remaining & (group == next_group)
            with released(
                spm_unit.simulation.temporary_branch("or_erdc_application")
            ) as application:
                application.set_input("or_erdc_filing_group_member", period, selected)
                extra = application.calculate("or_erdc_group_benefit", period)
            amount = amount + where(spm_unit.any(selected), extra, 0)
            remaining = remaining & ~selected
        return amount
