from policyengine_core.holders.helpers import get_input_branch, get_stored_input

from policyengine_us.model_api import *


class NDTANFCCAPPayment(Enum):
    NOT_STATED = "Not stated"
    PAYS = "Yes, CCAP pays all or part of it"
    PAYS_NOTHING = "No, CCAP pays nothing"


class nd_tanf_ccap_pays_for_care(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = NDTANFCCAPPayment
    default_value = NDTANFCCAPPayment.NOT_STATED
    label = "Whether CCAP pays for the North Dakota TANF family's child care"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm"
    documentation = (
        "Whether the Child Care Assistance Program (CCAP) pays any part of the "
        "family's child care for this month. With PAYS, no cost comes off for "
        "TANF. With PAYS_NOTHING, the cost in nd_tanf_work_child_care_expenses "
        "comes off, and the model counts no CCAP benefit for the month. Without "
        "an answer, the modeled CCAP benefit (nd_ccap) decides. An answer for a "
        "month holds for that month only, even with yearly NOT_STATED. With "
        "a stated yearly answer, a monthly change can carry forward to later "
        "months that year, so report each month if payments change. Direct "
        "inputs to nd_ccap still replace its calculation. Before April 2026 "
        "the state capped the deduction at the CCAP rate. The model lacks "
        "those historical rates and deducts nothing then."
    )

    def set_input(holder, period, array):
        yearly = NDTANFCCAPPayment.encode(np.atleast_1d(array))
        stated = yearly != NDTANFCCAPPayment.NOT_STATED
        current = yearly.copy()
        branch = get_input_branch(holder)
        for month in period.get_subperiods(MONTH):
            monthly = get_stored_input(holder, month, branch)
            answer = current.copy()
            if monthly is not None:
                changed = monthly != NDTANFCCAPPayment.NOT_STATED
                answer[changed] = monthly[changed]
                # Only a real yearly answer starts a continuing series.
                current[stated] = answer[stated]
            holder.set_input(month, answer, branch)

    # Core carries an entry over to later months unless this method is defined.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
