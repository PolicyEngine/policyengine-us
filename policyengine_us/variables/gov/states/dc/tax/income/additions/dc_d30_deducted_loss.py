from policyengine_us.model_api import *


class dc_d30_deducted_loss(Variable):
    value_type = float
    entity = Person
    label = "Federally deducted losses from DC businesses required to file D-30"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Enter the positive sum of this filer's federally deducted losses during "
        "DC residency from qualifying DC unincorporated businesses. Test each "
        "business separately for gross income over $12,000 and apply the "
        "exclusions in section 47-1808.01, including personal services over "
        "80% when capital is not a material income-producing factor. Enter "
        "zero if none qualify. Leave blank to estimate from net self-employment "
        "losses. On a joint return, enter an amount for each spouse who lost "
        "money on any business, farm, rental, estate or partnership, even beside "
        "other profit. The estimate stays until each spouse with a net "
        "self-employment loss has an entry. Any other loss left blank adds "
        "nothing. For tax years that begin before 2026, enter profit that was "
        "taxed on Form D-30 in dc_other_subtractions."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1805.02",
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1808.01",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_Schedule_I_021226.pdf",
    )
