from policyengine_us.model_api import *


class ms_tanf_reported_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF reported countable non-home real estate equity"
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    defined_for = StateCode.MS
    documentation = (
        "Enter the equity in real estate other than the home that counts for this "
        "TANF case in the month, after legal debt, including rental property away "
        "from the home property. Without a report nothing counts, even if "
        "household_other_real_estate_equity is entered, because that input shows "
        "neither the owner nor an exemption. For joint property, enter the share "
        "the case can reach (PDF pp. 405, 407). Leave out: a rented, occupied "
        "second house on the home property (p. 411); a new spouse's property for "
        "the one-time six months (p. 414); farming assets (p. 415); property "
        "titled to a parent on SSI (p. 421) or owned by a child on SSI (p. 472); "
        "property in probate or divorce litigation, or in a good-faith sale (p. "
        "428); and a minor's real estate, unless its value warrants legal steps "
        "to release it (p. 428). Leave out the property of a caretaker who isn't "
        "the parent if it puts the case over the limit, because the child can "
        "still qualify (p. 421). Of an unrelated adult's property, enter only "
        "what is made available. Of a stepparent's, enter that plus half of what "
        "the stepparent accumulated since the marriage (pp. 402-403). A report "
        "keeps its amount until the next month in which any unit reports, so "
        "supply every reporting unit's amount in each such month. Property "
        "doesn't count before July 2019."
    )
    # PDF pages 402-403, 405, 407, 411, 414-415, 421, 428, 472
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=402"
