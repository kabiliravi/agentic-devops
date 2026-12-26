"""Optional platform adapters. No infrastructure provisioning or automatic publishing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

COMMON = Path(__file__).resolve().parents[1]/".agents/skills/common"
sys.path.insert(0,str(COMMON))
import enterprise_ai as lab


def query(data):
    body=json.loads(data)
    if not isinstance(body,dict) or set(body)!={"question"} or not isinstance(body["question"],str) or not 1 <= len(body["question"]) <= 500:
        raise ValueError("Expected a short question")
    db=lab.connect()
    try:
        results=lab.retrieve(db,body["question"])
        return json.dumps({"sources":lab.assemble(results),"prompt_version":lab.VERSION}).encode()
    finally:
        db.close()


def authorized(header):
    key=os.getenv("SKILL_SERVICE_TOKEN","")
    return len(key)>=24 and hmac.compare_digest(header.encode(),("Bearer "+key).encode())


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        if self.path!="/search" or not authorized(self.headers.get("Authorization","")):
            return self.send_error(403)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 4096:
                raise ValueError
            self.connection.settimeout(10)
            result=query(self.rfile.read(size))
        except (ValueError,TimeoutError):
            return self.send_error(400)
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(result)))
        self.end_headers()
        self.wfile.write(result)


def grpc_server():
    import grpc
    def search(data,context):
        if not authorized(dict(context.invocation_metadata()).get("authorization","")):
            context.abort(grpc.StatusCode.UNAUTHENTICATED,"Access denied")
        try:
            return query(data)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,"Invalid question")
    server=grpc.server(ThreadPoolExecutor(max_workers=4),options=[("grpc.max_receive_message_length",4096)])
    server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler("skills.Guides",{
        "Search":grpc.unary_unary_rpc_method_handler(search)}),))
    server.add_insecure_port("127.0.0.1:50771")
    server.start()
    server.wait_for_termination()


def search_remote():
    from opensearchpy import OpenSearch
    endpoint=urlsplit(os.environ["SKILL_SEARCH_URL"])
    name=os.environ["SKILL_SEARCH_INDEX"]
    if (endpoint.scheme!="https" or not endpoint.hostname or endpoint.username is not None
            or endpoint.path not in ("","/") or endpoint.query or endpoint.fragment
            or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}",name)):
        raise ValueError("Expected an approved HTTPS endpoint and a single index")
    print("Read vector matches from",endpoint.hostname,name)
    question=input("Non-sensitive query > ")
    if not question or input("Type SEARCH to send its embedding > ")!="SEARCH":
        return
    model=str(Path(os.environ["SKILL_EMBEDDING_DIR"]).resolve(strict=True))
    vector=next(lab.vectors([question],model))
    client=OpenSearch(hosts=[{"host":endpoint.hostname,"port":endpoint.port or 443}],
        use_ssl=True,verify_certs=True,headers={"Authorization":"Bearer "+os.environ["SKILL_SEARCH_TOKEN"]})
    mapping=client.indices.get_mapping(index=name)[name]["mappings"]
    if mapping["properties"]["embedding"]["dimension"]!=len(vector) or mapping.get("_meta",{}).get("embedding_model")!=Path(model).name:
        raise ValueError("Model or dimension mismatch")
    result=client.search(index=name,body={"size":4,"_source":False,"query":{"knn":{"embedding":{"vector":vector,"k":4}}}})
    for hit in result["hits"]["hits"]:
        print(ascii(hit["_id"]),float(hit["_score"]))


def event():
    cases=json.loads((COMMON/"retrieval_cases.json").read_text("utf8"))
    db=lab.connect()
    try:
        scores=lab.evaluate(db,cases)
    finally:
        db.close()
    body=dict(scores, schema=1, catalog=lab.CATALOG, version=lab.VERSION)
    identity=json.dumps({k:v for k,v in body.items() if k!="mean_ms"},sort_keys=True)
    body["id"]=sha256(identity.encode()).hexdigest()
    return body


def publish(kind):
    payload=event()
    target=os.environ["SKILL_TOPIC"]
    if kind=="kafka":
        broker=os.environ["SKILL_BROKER"]
        print("Kafka over TLS",ascii(broker))
    print(kind,ascii(target),payload)
    if input("Type PUBLISH to send these aggregate scores > ")!="PUBLISH":
        return
    data=json.dumps(payload).encode()
    if kind=="kafka":
        from confluent_kafka import Producer
        producer=Producer({"bootstrap.servers":broker,"security.protocol":"SSL","enable.idempotence":True,
                           "ssl.certificate.location":os.environ["SKILL_CERT_FILE"],
                           "ssl.key.location":os.environ["SKILL_KEY_FILE"]})
        errors=[]
        producer.produce(target,data,key=payload["id"],on_delivery=lambda err,msg: errors.append(err))
        if producer.flush(20) or not errors or errors[0]:
            raise RuntimeError("Unconfirmed delivery")
    else:
        from google.cloud import pubsub_v1
        publisher=pubsub_v1.PublisherClient()
        publisher.publish(target,data,event_id=payload["id"]).result(timeout=20)
    print("Broker acknowledged",payload["id"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["rest","grpc","opensearch","event","kafka","pubsub"])
    mode=parser.parse_args().mode
    if mode in ("rest","grpc"):
        if len(os.getenv("SKILL_SERVICE_TOKEN",""))<24:
            raise ValueError("Supply a strong gateway token")
        if mode=="rest":
            ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
        else:
            grpc_server()
    elif mode=="opensearch":
        search_remote()
    elif mode=="event":
        print(json.dumps(event()))
    else:
        publish(mode)


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        raise SystemExit("Adapter stopped ("+type(exc).__name__+"). Check dependencies, scope and settings before retrying.") from None
