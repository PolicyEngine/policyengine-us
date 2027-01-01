from policyengine_us.model_api import *


class ssi_in_public_institution_full_month(Variable):
    value_type = bool
    entity = Person
    label = "SSI public institution residence for the full month"
    definition_period = MONTH
    default_value = False
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.211",
        "https://secure.ssa.gov/poms.nsf/lnx/0500520009",
    )
    documentation = """
    Supply full-month institutional residence, including transfers and
    authorized absences that preserve residence. Leave false for a jail stay
    that begins and ends within the month. Leave false for an applicable SSI
    community-residence, emergency-shelter, or medical-continuation exception.
    For a month split between a public institution and qualifying inpatient
    care, report the medical facility and its coverage for the medical rate.
    For jail or prison, also supply is_incarcerated for state programs.
    This entry records only reported full months. An answer for a single
    month stands, also a false one. The SSI exclusion also
    infers full months from is_incarcerated: each month between the first and
    the last of six or more months in a row with custody, or the whole calendar
    year if it has custody in all twelve months and no full month is entered.
    Three to five months in a row can also be several short stays, so enter
    their full months here.
    """
