def _n(i, name, typ, ver, pos, params, **extra):
    return {"id": i, "name": name, "type": f"n8n-nodes-base.{typ}", "typeVersion": ver, "position": pos, "parameters": params, **extra}


def build_workflow():
    nodes = [
        _n("1", "Webhook", "webhook", 2, [0, 0], {"httpMethod": "POST", "path": "lead", "responseMode": "responseNode", "options": {}}),
        _n("2", "E-posta var mı", "if", 2, [220, 0], {"conditions": {"options": {"caseSensitive": True}, "combinator": "and",
            "conditions": [{"leftValue": "={{ $json.body.email }}", "operator": {"type": "string", "operation": "notEmpty"}}]}}),
        _n("3", "CRM'e gönder", "httpRequest", 4.2, [440, -100], {"method": "POST", "url": "https://crm.example.com/api/leads", "authentication": "genericCredentialType",
            "genericAuthType": "httpHeaderAuth", "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json.body) }}", "options": {}},
           credentials={"httpHeaderAuth": {"id": "crmHeaderAuth", "name": "CRM Header Auth"}}, retryOnFail=True, maxTries=3, waitBetweenTries=1000, onError="continueErrorOutput"),
        _n("4", "Yanıt 400", "respondToWebhook", 1.1, [440, 120], {"respondWith": "json", "responseBody": "={{ { \"error\": \"email gerekli\" } }}", "options": {"responseCode": 400}}),
        _n("5", "Yanıt 200", "respondToWebhook", 1.1, [660, -180], {"respondWith": "json", "responseBody": "={{ { \"ok\": true } }}", "options": {"responseCode": 200}}),
        _n("6", "Yanıt 502", "respondToWebhook", 1.1, [660, -20], {"respondWith": "json", "responseBody": "={{ { \"error\": \"CRM\" } }}", "options": {"responseCode": 502}}),
    ]
    conn = {"Webhook": {"main": [[{"node": "E-posta var mı", "type": "main", "index": 0}]]},
            "E-posta var mı": {"main": [[{"node": "CRM'e gönder", "type": "main", "index": 0}], [{"node": "Yanıt 400", "type": "main", "index": 0}]]},
            "CRM'e gönder": {"main": [[{"node": "Yanıt 200", "type": "main", "index": 0}], [{"node": "Yanıt 502", "type": "main", "index": 0}]]}}
    return {"name": "Lead → CRM", "nodes": nodes, "connections": conn, "settings": {"executionOrder": "v1"}, "active": False}
