from policyengine_us.model_api import *


class tx_dart_paratransit_card_holder(Variable):
    value_type = bool
    entity = Person
    label = "Holds a Dallas Area Rapid Transit (DART) paratransit card"
    documentation = (
        "A DART paratransit card entitles the holder to free bus and train travel."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    # PDF pages 146-147
    reference = "https://dartorgcmsblob.dart.org/prod/docs/default-source/about-dart/2024-10-22-dart-board-of-directors-agenda-packet.pdf#page=146"
