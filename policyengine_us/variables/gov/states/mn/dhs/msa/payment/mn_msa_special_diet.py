from policyengine_us.model_api import *


class MNMSASpecialDiet(Enum):
    NONE = "No qualifying special diet"
    HIGH_PROTEIN = "High protein, at least 80 grams daily"
    CONTROLLED_PROTEIN_40_TO_60 = "Controlled protein, 40 to 60 grams, special products"
    CONTROLLED_PROTEIN_UNDER_40 = "Controlled protein, under 40 grams, special products"
    LOW_CHOLESTEROL = "Low cholesterol"
    HIGH_RESIDUE = "High residue"
    PREGNANCY_AND_LACTATION = "Pregnancy and lactation"
    GLUTEN_FREE = "Gluten free"
    LACTOSE_FREE = "Lactose free"
    ANTI_DUMPING = "Anti-dumping"
    HYPOGLYCEMIC = "Hypoglycemic"
    KETOGENIC = "Ketogenic"


class mn_msa_special_diet(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid prescribed special diet"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSASpecialDiet
    default_value = MNMSASpecialDiet.NONE
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128741",
    )
    documentation = (
        "Enter a verified diet prescribed by a professional authorized for "
        "the payment month only when another benefit cannot meet the cost. "
        "Minnesota expanded prescribing authority in 2017 from licensed "
        "physicians to include advanced practice registered nurses and "
        "physician assistants. Actual food expenditures are not required."
    )
