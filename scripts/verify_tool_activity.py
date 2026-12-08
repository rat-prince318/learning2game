"""One small live smoke case per game, in a fresh isolated store. No student study."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.rpg import noesis_ingest
from scripts.court_readiness_evidence import LESSON, environment_overrides
from scripts.verify_noesis_readiness import explicit_environment


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def event_summary(job):
    events = job.get("activity_events", [])
    tools = {e["span_id"] for e in events if e.get("kind") == "tool" and e["state"] != "skipped"}
    return {"status": job["status"], "events": len(events), "executed_tools": len(tools),
            "waiting_events": sum(e["state"] == "waiting" for e in events),
            "failed_tools": sum(e["state"] == "failed" and e["kind"] == "tool" for e in events)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    values, _ = explicit_environment(args.env_file)
    args.output.mkdir(parents=True, exist_ok=False)
    summary = {"mode": "live", "human_participants": 0, "purpose": "Tool-activity smoke verification only"}
    with environment_overrides({**values, "EDUGAME_MODE": "live", "EDUGAME_SERVICE_FACTORY": "",
                                "EDUGAME_SERVICE_TIMEOUT": "180"}):
        with TemporaryDirectory(prefix="activity-smoke-") as folder:
            with TestClient(create_app(data_dir=folder, demo=False)) as client:
                capabilities = client.get('/rpg/noesis/capabilities').json()
                if not capabilities.get("available"):
                    summary["status"] = "blocked_model_unavailable"
                    write(args.output / 'summary.json', summary)
                    print(json.dumps(summary)); return
                source = Path('docs/noesis-evidence/sources')
                files = [(name, (source / name).read_bytes()) for name in ('bounded-containers.zh.md','queue-state.png')]
                summary["noesis_inputs"] = [{"name":name,"sha256":hashlib.sha256(raw).hexdigest()} for name,raw in files]
                jid = noesis_ingest.start_ingest_job(client.app, files_payload=files, faction_id="lumina",
                    course_title="工具过程验收", lang="zh", request_limit=12)
                observed = False
                started = monotonic()
                while True:
                    job = client.get('/rpg/noesis/ingest/' + jid).json()
                    if job['status'] == 'running':
                        observed |= any(e['state'] == 'running' for e in job.get('activity_events', []))
                    if job['status'] in {'failed','completed'} or monotonic()-started > 240:
                        break
                    sleep(.15)
                write(args.output / 'noesis-job.json', job)
                summary['noesis'] = {**event_summary(job), 'observed_tool_before_completion':observed,
                    'observation_status':'finished' if job['status'] in {'failed','completed'} else 'observation_timeout',
                    'http_attempts':job.get('usage',{}).get('requests') if job['status'] in {'failed','completed'} else None,
                    'request_limit':12}
                print('Noesis: ' + json.dumps(summary['noesis']), flush=True)
                jobs = []
                def post_job(path, **kwargs):
                    response = client.post(path, **kwargs)
                    response.raise_for_status()
                    receipt = response.json()
                    result = client.get('/jobs/' + receipt['job_id']).json()
                    jobs.append(result)
                    if result['status'] == 'failed':
                        raise RuntimeError('recorded_job_failed')
                    return result
                try:
                    uploaded = post_job('/materials', files={'file':('authored-water-lesson.txt',LESSON.encode(),'text/plain')})
                    planned = post_job('/matching-plans',json={'material_id':uploaded['result']['material_id'],
                        'preferences':{'question_language':'en','learner_level':'beginner','goal':'preview','difficulty':'easy','pair_count':2}})
                    generated = post_job('/games',json={'plan_id':planned['result']['plan_id'],'confirmed':True})
                    summary['basketball'] = {'status':generated['status'],'stages':[event_summary(j) for j in jobs]}
                except Exception:
                    summary['basketball'] = {'status':'failed','stages':[event_summary(j) for j in jobs]}
                write(args.output / 'basketball-jobs.json',jobs)
                print('Basketball: ' + json.dumps(summary['basketball']), flush=True)
                # A slow Noesis call may finish while the basketball case runs.
                final = noesis_ingest.get_ingest_job(jid)
                if final and final['status'] in {'failed','completed'}:
                    write(args.output / 'noesis-final-job.json',final)
                    summary['noesis_final'] = {**event_summary(final), 'observation_status':'finished',
                        'http_attempts':final.get('usage',{}).get('requests')}
    write(args.output / 'summary.json',summary)


if __name__ == '__main__':
    main()
