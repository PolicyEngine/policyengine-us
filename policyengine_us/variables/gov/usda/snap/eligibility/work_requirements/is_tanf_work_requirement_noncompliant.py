from policyengine_us.model_api import *


class is_tanf_work_requirement_noncompliant(Variable):
    value_type = bool
    entity = Person
    label = "Does not comply with TANF work requirements"
    documentation = (
        "Whether this person does not comply with the work requirements of the "
        "Temporary Assistance for Needy Families (TANF) program. SNAP assumes "
        "a covered parent complies in months with aid, or all year when only "
        "annual receipt is known. Aid ends in each month with is_tanf_enrolled "
        "entered as false after a true answer earlier that year or for the year. "
        "A D.C. sanction counts when dc_tanf_work_sanction_rate is entered "
        "above zero and exactly one assistance unit member fails the work test. "
        "For a personal refusal, a yearly answer starts the year. "
        "Each monthly answer applies until this person's next answer or year "
        "end. False clears a reported refusal but not a sanction. An explicit "
        "SNAP time-limit answer controls its own period. This input does not "
        "change the grant."
    )
    definition_period = MONTH
    default_value = False
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/607#e",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(iii)",
    )
