#step one, write training examples with a teacher model through the apps own prompts, python3 distill/generate.py
import argparse
import random
import sys
from pathlib import Path

#rule 0: importing common puts the backend and bench folders on the import path
import common
import replyChecks
import prompts
import teacher
import topics
from learnanything.modules.common import stepText

qualities = ["good", "partly", "not yet"]


#how many calls of a role one topic gets, the base count times the scale, at least one for a role with a count
def countFor(config, role, scale):
    base = config["generate"]["perTopic"].get(role, 0)
    if base <= 0:
        return 0
    return max(1, round(base * scale))


#the roles to generate, a role that others build on is added with it
def wantedRoles(roles):
    want = list(roles)
    if "explain" in want and "section" not in want:
        want.append("section")
    if "section" in want and "outline" not in want:
        want.append("outline")
    return want


#the number of teacher calls and the output tokens of a plan, for the dry run, limits sets the tokens per call
def planTotals(config, want, nTopics, scale, limits):
    calls = {}
    tokens = 0
    for role in want:
        n = countFor(config, role, scale) * nTopics
        calls[role] = n
        tokens += n * limits[role]
        if role == "explain":
            calls["learner"] = n
            tokens += n * limits["side"]
    if "section" in want or "summary" in want:
        n = nTopics
        if "summary" in want:
            n = nTopics * countFor(config, "summary", scale)
        calls["passage"] = n
        tokens += n * limits["side"]
    return calls, tokens


#writes the raw examples of every topic, finished calls of an earlier run are reused
class Generator:

    def __init__(self, config, teacherModel, want, scale, outDir):
        self.config = config
        self.teacher = teacherModel
        self.want = want
        self.scale = scale
        self.outDir = outDir
        self.limits = config["generate"]["maxTokens"]
        self.seed = config["generate"]["seed"]
        self.done = {}
        self.fresh = 0
        self.reused = 0
        self.failed = 0
        self.loadDone()

    #the records written by an earlier run, by id
    def loadDone(self):
        for role in common.allRoles + ["side"]:
            for row in common.readJsonl(self.outDir / f"{role}.jsonl"):
                self.done[row["id"]] = row

    #the reply of a plain text side call, kept in side.jsonl so a rerun does not ask again
    def side(self, jobId, messages):
        if jobId in self.done:
            self.reused += 1
            return self.done[jobId]["reply"]
        reply = self.teacher.ask(messages, None, self.limits["side"])
        if reply is None:
            self.failed += 1
            return None
        row = {"id": jobId, "reply": reply.strip()}
        common.appendJsonl(self.outDir / "side.jsonl", row)
        self.done[jobId] = row
        self.fresh += 1
        return row["reply"]

    #the record of one job, from the earlier run or from a new teacher call, None when the call failed
    def call(self, job):
        jobId = job["id"]
        if jobId in self.done:
            self.reused += 1
            return self.done[jobId]
        reply = self.teacher.ask(job["messages"], job["schema"], self.limits[job["role"]])
        if reply is None:
            self.failed += 1
            return None
        teacherMessages = prompts.toDicts(job["messages"])
        student = prompts.studentMessages(job["role"], teacherMessages, job["meta"])
        row = {"id": jobId, "role": job["role"], "topic": job["meta"]["topic"], "teacher": teacherMessages,
               "student": student, "reply": reply.strip(), "meta": job["meta"]}
        common.appendJsonl(self.outDir / f"{job['role']}.jsonl", row)
        self.done[jobId] = row
        self.fresh += 1
        return row

    #the usable outlines of a topic
    def outlines(self, topic):
        found = []
        for k in range(countFor(self.config, "outline", self.scale)):
            row = self.call(prompts.outlineJob(topic, f"outline-{topic['index']:03d}-{k}"))
            if row is None:
                continue
            clean = replyChecks.cleanOutline(row["reply"], row["meta"])
            if clean is not None:
                found.append(clean)
        return found

    #the teaching sections of the outlines as pairs of outline and index
    def teachingSections(self, found):
        pairs = []
        for outline in found:
            for i in range(len(outline["sections"])):
                if outline["sections"][i]["kind"] in ("teach", "toolkit", "code", "connections"):
                    pairs.append((outline, i))
        return pairs

    #write the section drafts of a topic, returns the clean drafts that pass the checks
    def sections(self, topic, found, passage):
        drafts = []
        pairs = self.teachingSections(found)
        rng = random.Random(self.seed + topic["index"])
        rng.shuffle(pairs)
        for k in range(min(len(pairs), countFor(self.config, "section", self.scale))):
            outline, i = pairs[k]
            use = ""
            if k % 2 == 0 and passage:
                use = passage
            job = prompts.sectionJob(topic, outline, i, use, f"section-{topic['index']:03d}-{k}")
            row = self.call(job)
            if row is None:
                continue
            clean = replyChecks.cleanDraft(row["reply"], row["meta"])
            if clean is not None:
                drafts.append(clean)
        return drafts

    #write the explanation checks of a topic from steps of the drafts
    def explains(self, topic, drafts):
        steps = []
        for d in drafts:
            for st in d["steps"]:
                text = stepText(st)
                if len(text) >= 150:
                    steps.append((st["title"], text))
        rng = random.Random(self.seed * 7 + topic["index"])
        for k in range(countFor(self.config, "explain", self.scale)):
            if not steps:
                return
            title, text = rng.choice(steps)
            quality = qualities[(k + topic["index"]) % 3]
            said = self.side(f"learner-{topic['index']:03d}-{k}", prompts.learnerCall(title, text, quality))
            if not said:
                continue
            self.call(prompts.explainJob(topic, title, text, said, quality, f"explain-{topic['index']:03d}-{k}"))

    #write the tutor answers of a topic
    def tutors(self, topic):
        for k in range(countFor(self.config, "tutor", self.scale)):
            seed = self.seed * 1000 + topic["index"] * 10 + k
            self.call(prompts.tutorJob(topic, f"tutor-{topic['index']:03d}-{k}", seed))

    #write the summaries of a topic, each from its own passage
    def summaries(self, topic):
        for k in range(countFor(self.config, "summary", self.scale)):
            passage = self.passage(topic, k)
            if passage:
                self.call(prompts.summaryJob(topic, passage, f"summary-{topic['index']:03d}-{k}"))

    #the source passage of a topic, written by the teacher
    def passage(self, topic, k):
        return self.side(f"passage-{topic['index']:03d}-{k}", prompts.passageCall(topic))

    #everything of one topic
    def topic(self, topic):
        found = []
        drafts = []
        if "outline" in self.want:
            found = self.outlines(topic)
        if "section" in self.want and found:
            drafts = self.sections(topic, found, self.passage(topic, 0))
        if "explain" in self.want:
            self.explains(topic, drafts)
        if "tutor" in self.want:
            self.tutors(topic)
        if "summary" in self.want:
            self.summaries(topic)


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="generate training examples with a teacher model")
    common.addCommon(parser)
    parser.add_argument("--fake", action="store_true", help="use the apps fake model runtime, for tests")
    parser.add_argument("--topics", default="", help="topic file, default from the config")
    parser.add_argument("--limit", type=int, default=0, help="use only the first n topics")
    parser.add_argument("--scale", type=float, default=1.0, help="multiply the number of calls per topic")
    return parser.parse_args(argv)


def main(argv=None, teacherModel=None):
    args = parseArgs(argv)
    config = common.loadConfig(args.config)
    roles = common.pickRoles(args.roles)
    if config is None or roles is None:
        return 1
    topicPath = Path(args.topics or config["paths"]["topics"])
    if not topicPath.is_absolute() and not topicPath.exists():
        topicPath = common.root / topicPath
    found = topics.readTopics(topicPath)
    if args.limit > 0:
        found = found[:args.limit]
    if not found:
        print("No topics to use")
        return 1
    want = wantedRoles(roles)
    calls, worst = planTotals(config, want, len(found), args.scale, config["generate"]["maxTokens"])
    calls, typical = planTotals(config, want, len(found), args.scale, config["generate"]["typicalTokens"])
    speed = config["teacher"].get("tokensPerSecond", 15)
    print(f"Topics {len(found)}, roles {', '.join(want)}")
    print(f"Teacher calls {calls}")
    print(f"Typically {typical} output tokens, about {typical / speed / 3600:.1f} hours at {speed} tokens per second")
    print(f"At most {worst} output tokens, about {worst / speed / 3600:.1f} hours")
    if args.dryRun:
        print("Dry run, nothing was asked or written")
        return 0
    if teacherModel is None:
        teacherModel = teacher.makeTeacher(config, args.fake)
    outDir = common.folderOf(config, "data") / "raw"
    outDir.mkdir(parents=True, exist_ok=True)
    gen = Generator(config, teacherModel, want, args.scale, outDir)
    for t in found:
        gen.topic(t)
        print(f"topic {t['index'] + 1} of {len(found)} done, new {gen.fresh}, reused {gen.reused}, failed {gen.failed}")
    print(f"Wrote raw examples to {outDir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
