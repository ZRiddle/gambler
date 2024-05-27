from tools.db import Line


def build_payload(line: Line, amount: float) -> dict:
    """Build payload to place a bet."""
    bet_amount_cents = int(amount * 100)
    return {
        'device': 'DESKTOP',
        'channel': 'WEB_BS',
        'selections':
            {
                'selection': [
                    {
                        'outcomeId': line.outcome_id,
                        'id': 0,
                        'system': 'A',
                        'priceId': line.price_id,
                        'oddsFormat': 'AMERICAN'
                    }]
            },
        'groups': {
            'group': [
                {
                    'id': 0, 'type': 'STRAIGHT', 'groupSelections': [
                    {
                        'groupSelection': [
                            {'selectionId': 0, 'order': 0, 'isBanker': False}
                        ]
                    }]
                }]
        },
        'bets': {
            'bet': [
                {
                    'betGroups': {'groupId': [0]},
                    'betType': 'SINGLE',
                    'isBox': False,
                    'oddsFormat': 'AMERICAN',
                    'specifyingRisk': True,
                    'stakePerLine': bet_amount_cents  # This is cents
                }
            ]
        }
    }
