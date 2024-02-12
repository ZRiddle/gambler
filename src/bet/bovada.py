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