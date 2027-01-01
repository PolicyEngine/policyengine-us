from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def fill_blank_months(holder, period, array):
    """Apply a yearly entry only to months each person left blank."""
    simulation = holder.simulation
    branch = simulation.branch_name
    for month in period.get_subperiods(MONTH):
        values = array
        if has_input_for_period(simulation, holder.variable.name, month):
            entered = holder.get_array(month, branch)
            values = np.where(entered >= 0, entered, array)
        holder.set_input(month, values, branch)


class md_tca_monthly_business_receipts(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    # Keep a default stored for the year at -1 in every month.
    quantity_type = STOCK
    set_input = fill_blank_months
    defined_for = StateCode.MD
    label = "Gross business receipts in the month for Maryland TCA"
    documentation = (
        "Enter each month's gross business receipts, including zero for a month "
        "without receipts. An entry for the year supplies the monthly amount "
        "for each blank month. Otherwise, blank months or -1 share what the "
        "reported months leave of md_tca_business_receipts. Without annual "
        "receipts, each uses one twelfth of nonnegative net profit."
    )
    reference = "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc"

    def formula(person, period, parameters):
        # Keep blanks distinct from reported zeroes, even after a reported month.
        return person.filled_array(-1)
