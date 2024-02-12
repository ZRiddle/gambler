"""
fetch("https://services.bovada.lv/services/sports/bet/betslip", {
  "headers": {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "same-origin",
    "sec-fetch-site": "same-origin",
    "traceid": "0943eefa-a083-4602-ad2b-77f7eeb4cd74",
    "x-channel": "desktop",
    "x-session-id": "Bearer REDACTED"
  },
  "referrer": "https://services.bovada.lv/",
  "referrerPolicy": "strict-origin",
  "body": "{\"device\":\"DESKTOP\",\"channel\":\"WEB_BS\",\"selections\":{\"selection\":[{\"outcomeId\":\"1536001539\",\"id\":0,\"system\":\"A\",\"priceId\":\"15686756001\",\"oddsFormat\":\"AMERICAN\"}]},\"groups\":{\"group\":[{\"id\":0,\"type\":\"STRAIGHT\",\"groupSelections\":[{\"groupSelection\":[{\"selectionId\":0,\"order\":0,\"isBanker\":false}]}]}]},\"bets\":{\"bet\":[{\"betGroups\":{\"groupId\":[0]},\"betType\":\"SINGLE\",\"isBox\":false,\"oddsFormat\":\"AMERICAN\",\"specifyingRisk\":true,\"stakePerLine\":100}]}}",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});
"""
payload = {
    'device': 'DESKTOP',
    'channel': 'WEB_BS',
    'selections':
        {'selection': [
            {'outcomeId': '1536001539',
             'id': 0,
             'system': 'A',
             'priceId': '15686756001',
             'oddsFormat': 'AMERICAN'
            }]
        },
    'groups': {
        'group': [
            {'id': 0, 'type': 'STRAIGHT', 'groupSelections': [
                {'groupSelection': [
                    {'selectionId': 0, 'order': 0, 'isBanker': False}
                ]}]}]
    }, 'bets': {
        'bet': [
            {'betGroups':
                 {'groupId': [0]},
             'betType': 'SINGLE',
             'isBox': False,
             'oddsFormat': 'AMERICAN',
             'specifyingRisk': True,
             'stakePerLine': 100}  # This is cents
        ]}}


# Check status of bet:
"""
fetch("https://services.bovada.lv/services/sports/bet/betslip/0922a76b-3ce0-3f55-aed4-f67c7c214baf", {
  "headers": {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "same-origin",
    "sec-fetch-site": "same-origin",
    "traceid": "ae821478-f2aa-4089-8a3c-9f91f8a83356",
    "x-channel": "desktop",
    "x-session-id": "Bearer REDACTED"
  },
  "referrer": "https://services.bovada.lv/",
  "referrerPolicy": "strict-origin",
  "body": null,
  "method": "GET",
  "mode": "cors",
  "credentials": "include"
});
"""





# Balances
"""
fetch("https://services.bovada.lv/services/wallet-gateway/v1/profiles/344014f8-3cda-4552-9ebe-b84810038dc3/balances", {
  "headers": {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "same-origin",
    "sec-fetch-site": "same-origin",
    "traceid": "78a45b87-1e7c-4c96-8325-311fa9c6508e",
    "x-channel": "desktop"
  },
  "referrer": "https://services.bovada.lv/",
  "referrerPolicy": "strict-origin",
  "body": null,
  "method": "GET",
  "mode": "cors",
  "credentials": "include"
});
"""

resp = [
    {
        "type": "Unlocked",
        "amount": 26.77,
        "currency": "USD"
    },
    {
        "type": "Locked",
        "amount": 675.28,
        "currency": "USD"
    },
    {
        "type": "Bonus",
        "amount": 0.00,
        "currency": "USD"
    },
    {
        "type": "NonPlayableBonus",
        "amount": 0,
        "currency": "USD"
    },
    {
        "type": "PendingWithdrawal",
        "amount": 0,
        "currency": "USD"
    },
    {
        "type": "Withdrawable",
        "amount": 26.77,
        "currency": "USD"
    },
    {
        "type": "Playable",
        "amount": 702.05,
        "currency": "USD"
    },
    {
        "type": "PlayableSports",
        "amount": 702.05,
        "currency": "USD"
    },
    {
        "type": "PlayableCasino",
        "amount": 702.05,
        "currency": "USD"
    },
    {
        "type": "PlayablePoker",
        "amount": 702.05,
        "currency": "USD"
    },
    {
        "type": "PlayableHorses",
        "amount": 702.05,
        "currency": "USD"
    },
    {
        "type": "Total",
        "amount": 702.05,
        "currency": "USD"
    }
]

# Txns
"""
{
    "items": [
        {
            "id": "BGSS_45107521652_1521776089_LOST",
            "timestamp": "2024-02-12T17:20:39.098Z",
            "productGroupId": "BGSS_45107521652_1521776089_LOST",
            "productGroupTimestamp": "2024-02-12T17:20:39.098Z",
            "aggregate": {
                "wallet": {
                    "currency": "USD",
                    "delta": {
                        "total": 0,
                        "credit": 0,
                        "debit": 0,
                        "byType": {},
                        "internal": {
                            "total": 0
                        },
                        "external": {
                            "total": 0,
                            "byType": {}
                        }
                    },
                    "balance": {
                        "total": 440.44,
                        "byType": {
                            "UnlockedFunds": {
                                "total": 381.11
                            },
                            "BonusFunds": {
                                "total": 59.33
                            }
                        },
                        "external": {
                            "total": 0
                        }
                    },
                    "category": "BGS-SB-ST",
                    "categories": [
                        "BGS-SB-ST"
                    ],
                    "references": [
                        "24021895841227"
                    ],
                    "transactions": [
                        "BGSS_45107521652_1521776089_LOST"
                    ],
                    "createdAt": "2024-02-12T17:20:39.098Z",
                    "count": 1,
                    "numberOfPayouts": -1
                },
                "bonus": {
                    "bonuses": [
                        {
                            "id": "23c59080-5203-4864-97a9-1ba2cc23c02f",
                            "externalId": "ecdc4385-d903-4e0d-ac0c-0120737bbfcb",
                            "balance": 59.33,
                            "products": [
                                "SPORTS",
                                "HORSES",
                                "CASINO"
                            ],
                            "nameHash": "2758543966"
                        }
                    ],
                    "deltas": [],
                    "lastBalanceUpdate": "2024-02-12T17:20:39.098Z",
                    "balance": {
                        "byProduct": {}
                    }
                },
                "sports": {
                    "txType": "Settled",
                    "betDescription": "Single",
                    "currencyCode": "USD",
                    "risk": 1.0,
                    "win": 2.6,
                    "outcome": "Loss",
                    "selections": [
                        {
                            "description": "Shintaro Mochizuki/*BRU:OPP:503814*/",
                            "price": "+260",
                            "period": "Match",
                            "outcome": "Loss",
                            "market": {
                                "description": "Head To Head"
                            },
                            "event": {
                                "description": "{Thanasi Kokkinakis/*BRU:OPP:71280*/} vs {Shintaro Mochizuki/*BRU:OPP:503814*/}",
                                "path": "Tennis - Delray Beach - ",
                                "date": "2024-02-12T16:00:00Z"
                            }
                        }
                    ],
                    "leg": "",
                    "price": "+260"
                }
            }
        },
        {
            "id": "BGSS_24021895862187_P",
            "timestamp": "2024-02-12T16:08:34.541Z",
            "productGroupId": "BGSS_24021895862187_P",
            "productGroupTimestamp": "2024-02-12T16:08:34.541Z",
            "aggregate": {
                "wallet": {
                    "currency": "USD",
                    "delta": {
                        "total": -1.0,
                        "credit": 0,
                        "debit": -1.0,
                        "byType": {
                            "BonusFunds": {
                                "total": -1.0,
                                "credit": 0,
                                "debit": -1.0
                            }
                        },
                        "internal": {
                            "total": 0
                        },
                        "external": {
                            "total": 0,
                            "byType": {}
                        }
                    },
                    "balance": {
                        "total": 440.44,
                        "byType": {
                            "UnlockedFunds": {
                                "total": 381.11
                            },
                            "BonusFunds": {
                                "total": 59.33
                            }
                        },
                        "external": {
                            "total": 0
                        }
                    },
                    "category": "BGS-SB-PL",
                    "categories": [
                        "BGS-SB-PL"
                    ],
                    "references": [
                        "24021895862187"
                    ],
                    "transactions": [
                        "BGSS_24021895862187_P"
                    ],
                    "createdAt": "2024-02-12T16:08:34.541Z",
                    "count": 1,
                    "resolutionDate": "2024-04-14T17:00:00Z",
                    "numberOfPayouts": 1
                },
                "bonus": {
                    "bonuses": [
                        {
                            "id": "23c59080-5203-4864-97a9-1ba2cc23c02f",
                            "externalId": "ecdc4385-d903-4e0d-ac0c-0120737bbfcb",
                            "balance": 59.33,
                            "products": [
                                "SPORTS",
                                "HORSES",
                                "CASINO"
                            ],
                            "nameHash": "2758543966"
                        }
                    ],
                    "deltas": [
                        {
                            "id": "23c59080-5203-4864-97a9-1ba2cc23c02f",
                            "externalId": "ecdc4385-d903-4e0d-ac0c-0120737bbfcb",
                            "amount": -1.0,
                            "nameHash": "2758543966"
                        }
                    ],
                    "lastBalanceUpdate": "2024-02-12T16:08:34.541Z",
                    "balance": {
                        "byProduct": {}
                    }
                },
                "sports": {
                    "txType": "Placed",
                    "betDescription": "Single",
                    "currencyCode": "USD",
                    "risk": 1.0,
                    "win": 1.45,
                    "selections": [
                        {
                            "description": "Hapoel Nir Ramat Hasharon FC/*BRU:OPP:36274*/",
                            "price": "+145",
                            "period": "Regulation Time",
                            "market": {
                                "description": "Win/Draw/Win"
                            },
                            "event": {
                                "description": " Sektzia Ness Ziona/*BRU:OPP:34525*/ vs Hapoel Nir Ramat Hasharon FC/*BRU:OPP:36274*/",
                                "path": "Soccer - Europe - Israel/*LS:EP:CNTRY:6046:60*/ - National League/*BRU:EP:LG:1:727*/",
                                "date": "2024-02-12T17:00:00Z"
                            }
                        }
                    ],
                    "price": "+145"
                }
            }
        },
"""