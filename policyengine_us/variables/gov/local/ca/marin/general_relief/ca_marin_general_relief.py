from policyengine_us.model_api import *


class ca_marin_general_relief(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Marin County General Relief"
    definition_period = MONTH
    defined_for = "ca_marin_general_relief_eligible"
    reference = (
        "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=17",
        "https://hhs.marincounty.gov/services/get-cash-assistance-myself-general-relief/general-relief-cash-assistance",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=10",
    )

    def formula(spm_unit, period, parameters):
        grant = spm_unit("ca_marin_general_relief_max_grant", period)
        net_income = spm_unit("ca_marin_general_relief_net_income_in_month", period)
        # Section 1.5 ends the aid once nobody has months left.
        payable = spm_unit.any(
            spm_unit.members("ca_marin_general_relief_payable_person", period)
        )
        return payable * max_(grant - net_income, 0)
