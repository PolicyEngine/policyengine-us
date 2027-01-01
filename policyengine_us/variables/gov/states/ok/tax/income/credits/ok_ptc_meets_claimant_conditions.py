from policyengine_us.model_api import *


class ok_ptc_meets_claimant_conditions(Variable):
    value_type = bool
    entity = Person
    label = "Can this person claim Oklahoma's property tax credit?"
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93068",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/538-H-2025.pdf#page=3",
    )
    documentation = """
    Enter false if the person did not own or jointly own and maintain the
    home, did not provide their own support, or was not an Oklahoma resident
    and domiciled in Oklahoma for the whole year. For someone under 65, also
    enter false if they were not totally disabled under Form 538-H for the
    full year. This requires a medically determined physical or mental
    impairment expected to last at least 12 continuous months that prevents
    any substantial gainful activity.

    Leave blank or enter true to keep the person as a possible claimant.
    An answer counts only for the year in which it is entered.
    The credit still checks age or disability, income and homestead taxes.
    """

    def formula(person, period, parameters):
        # Form 538-H asks about one year, so an earlier false isn't carried on.
        return np.ones(person.count, dtype=bool)
