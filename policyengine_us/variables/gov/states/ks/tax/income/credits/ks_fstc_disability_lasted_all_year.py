from policyengine_us.model_api import *


class ks_fstc_disability_lasted_all_year(Variable):
    value_type = bool
    entity = Person
    label = "Disability lasted the whole tax year for the Kansas food sales tax credit"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Whether this filer's or spouse's disability lasted the whole tax "
        "year, as Kansas's food sales tax credit asks. The default is yes. "
        "Enter false for a year in which the disability began or ended. "
        "That counts only for the year it is entered for. It applies to "
        "is_permanently_and_totally_disabled and is_disabled. It doesn't "
        "change the credit for blindness, age or a dependent child, and no "
        "other program reads it."
    )
    reference = (
        # K.S.A. 79-32,271(c): "During the entire tax year".
        "https://kslegislature.gov/b2025_26/laws/079_000_0000_chapter/079_032_0000_article/079_032_0271_section/079_032_0271_k/",
        "https://www.ksrevenue.gov/pdf/ip22.pdf#page=17",
    )
