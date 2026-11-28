import io
import json
import unittest
from unittest.mock import patch

import episode


class ConsultationTests(unittest.TestCase):
    def start(self, mode="tenant", actor="haejin"):
        return episode.start(actor, mode)["session"]

    def send(self, token, turn, line, reaction="neutral", intent="continue", topics=(), note="",
             trigger="", price="", document="", signals=()):
        verdict = dict(reply="확인해 볼게요.", reason="상담 대사를 기록했다.", reaction=reaction,
                       intent=intent, topics=list(topics), remember=note,
                       trigger_quote=trigger, price_quote=price, document_quote=document, signals=list(signals))
        payload = dict(session=token, turn=turn, answer=line)
        with patch.object(episode, "evaluate", return_value=verdict) as agent:
            return episode.submit(payload, "", ""), agent.call_count

    def test_two_perspectives_have_independent_stakes(self):
        with self.assertRaises(episode.EpisodeError):
            self.start("guide", "haejin")
        tenant = self.start()
        first, _ = self.send(tenant, 1, "1억은 호가죠?", topics=["price_gap"], price="1억은 호가죠?")
        again, calls = self.send(tenant, 1, "1억은 호가죠?")
        self.assertEqual((first, 0), (again, calls))
        same, _ = self.send(tenant, 2, "전단 금액이 맞죠?", topics=["price_gap"])
        self.assertEqual(same["suspicion"], 1)
        signed, _ = self.send(tenant, 3, "지금 계약할게요.", intent="commit")
        self.assertEqual((signed["ending"], signed["reply"]), ("signed", episode.SIGNED_REPLIES["haejin"]))
        with self.assertRaises(episode.EpisodeError):
            self.send(tenant, 4, "다음 대화")
        guide = self.start("guide", "seorin")
        self.assertEqual(self.send(guide, 1, "안전합니다.", reaction="unsupported", trigger="안전합니다.")[0]["suspicion"], 1)
        self.assertEqual(self.send(guide, 2, "지금 하세요.", reaction="pressure", trigger="지금 하세요.")[0]["ending"], "stopped")

    def test_meter_requires_player_evidence_and_deduplicates_checks(self):
        token = self.start()
        line = "그럼 2천은 반드시 손해죠?"
        wrong, _ = self.send(token, 1, line, "misconception", topics=episode.TOPICS, price=line, document="등기를 보여주세요")
        self.assertEqual((wrong["suspicion"], wrong["events"], wrong["misconception"]), (0, [], True))
        line = "전단이 희망가예요?"
        self.send(token, 2, line, price=line)
        repeat, _ = self.send(token, 3, line, price=line)
        self.assertEqual((repeat["checks"], repeat["raised"]), (["price"], False))
        line = "등기를 보여주세요."
        request, _ = self.send(token, 4, line, document=line)
        self.assertEqual((request["suspicion"], request["ending"]), (2, None))
        self.assertEqual(request["events"], [{"kind": "document", "quote": line}])
        guide = self.start("guide", "yunseo")
        unmatched, _ = self.send(guide, 1, "장담할 수 없어요.", "unsupported", trigger="전부 안전해요.")
        self.assertEqual(unmatched["suspicion"], 0)

    def test_agent_memory_outlives_recent_window_but_is_scoped_to_visit(self):
        token = self.start()
        self.send(token, 1, "이삿날은 5월 8일이에요.", note="5월 8일")
        for i in range(2, 6):
            self.send(token, i, "대화 "+str(i), note="없는 사실")
        verdict = dict(reply="5월 8일이라고 하셨어요.", reason="말한 날짜", intent="continue",
                       reaction="neutral", topics=[], remember="", trigger_quote="", price_quote="", document_quote="")
        def reply(request, **kwargs):
            context = json.loads(json.loads(request.data)["input"])
            self.assertEqual(len(context["recent"]), 3)
            self.assertEqual(context["player_notes"], ["5월 8일"])
            self.assertEqual(context["recent"][0]["player"], "대화 3")
            result = {"output": [{"content": [{"type": "output_text", "text": json.dumps(verdict)}]}]}
            return io.BytesIO(json.dumps(result).encode())
        with patch("episode.urllib.request.urlopen", side_effect=reply):
            result = episode.submit(dict(session=token, turn=6, answer="언제라고 했죠?"), "model", "test")
            self.assertEqual(result["reply"], verdict["reply"])
        self.assertEqual(episode._sessions[self.start()].notes, [])

    def test_learning_closes_only_when_the_player_has_addressed_both_topics(self):
        session = self.start("guide", "yunseo")
        r, _ = self.send(session, 1, "매도 희망가예요.", "grounded", "resolved", ["price_gap"])
        self.assertIsNone(r["ending"])
        r, _ = self.send(session, 2, "등기와 실거래를 함께 봐요.", "grounded", "resolved", ["verification"])
        self.assertEqual(r["ending"], "held")

    def test_story_and_selected_tenant_carry_through_to_the_record(self):
        for guest, story in episode.GUIDE_STORIES.items():
            case = episode.GUIDE_CASES.get(story)
            greeting = case["tenant_opening"] if case else episode.TENANT_OPENINGS[guest]
            visit = episode.start("haejin", "tenant", guest)
            self.assertEqual((visit["question"], visit["price_note"]), (greeting, "" if case else episode.EVIDENCE["price_basis"]))
            self.assertEqual(episode._sessions[visit["session"]].guest, guest)
            record, _ = self.send(visit["session"], 1, "오늘은 보류할게요.", intent="hold")
            self.assertEqual(record["question"], greeting)
        for args in [("haejin", "tenant", "haejin"), ("yunseo", "guide", "daon"), ("haejin", "tenant", None, "mortgage")]:
            with self.assertRaises(episode.EpisodeError):
                episode.start(*args)
        self.assertEqual(episode.start("haejin", "tenant")["question"], episode.OPENINGS["haejin"])

    def test_leaving_and_running_out_of_turns_are_distinct(self):
        for intent in ("leave", "continue"):
            session = self.start()
            for turn in range(1, episode.MAX_TURNS):
                self.send(session, turn, "질문")
            end, _ = self.send(session, episode.MAX_TURNS, "마지막 대사", intent=intent)
            self.assertEqual(end["ending"], "finished")
            self.assertEqual(end.get("timed_out", False), intent == "continue")

    def test_formal_signature_is_distinct_from_a_first_payment_request(self):
        for actor in episode.GUIDE_STORIES:
            token = self.start("guide", actor)
            offer, _ = self.send(token, 1, "가계약금을 먼저 보내실래요?")
            self.assertIsNone(offer["ending"])
            signed, _ = self.send(token, 2, "오늘 정식 계약을 체결할까요?", intent="offer")
            self.assertEqual((signed["ending"], signed["reply"]), ("signed", episode.SIGNED_REPLIES[actor]))
            replay, calls = self.send(token, 2, "오늘 정식 계약을 체결할까요?")
            self.assertEqual((signed, 0), (replay, calls))
        guest = self.start("guide", "yunseo")
        self.assertIsNone(self.send(guest, 1, "계약하실래요?", intent="offer")[0]["ending"])
        self.assertEqual(self.send(guest, 2, "오늘은 그만하죠.", intent="leave")[0]["ending"], "finished")

    def test_character_cases_are_bound_to_actor_and_have_their_own_material(self):
        for actor, story in episode.GUIDE_STORIES.items():
            visit = episode.start(actor, "guide")
            self.assertEqual(visit["story"], story)
            if actor != "yunseo":
                self.assertEqual(visit["case_file"]["paper"], episode.GUIDE_CASES[story]["paper"])
                self.assertEqual(visit["price_note"], "")
                self.assertEqual(episode.start(actor,"guide",story="underwater")["story"], story)
        with self.assertRaises(episode.EpisodeError):
            episode.start("seorin", "guide", story="proxy")

    def test_recognized_risk_ends_new_cases_without_a_contract(self):
        for actor in ("seorin","daon"):
            case = episode.GUIDE_CASES[episode.GUIDE_STORIES[actor]]
            token = self.start("guide",actor)
            keys = list(case["points"])
            def evidence(group, quote):
                return [dict(kind=k,quote=quote) for k in case["points"][group]]
            first, _ = self.send(token,1,"정식 계약할까요?",intent="offer",signals=evidence(keys[0],"없던 말"))
            self.assertEqual((first["checks"],first["ending"]),([],None))
            second, _ = self.send(token,2,"앞의 항목부터 확인해요.",signals=evidence(keys[0],"앞의 항목"))
            self.assertEqual(second["checks"],[keys[0]])
            again, calls = self.send(token,2,"앞의 항목부터 확인해요.")
            self.assertEqual((again,calls),(second,0))
            third, _ = self.send(token,3,"나머지도 확인해요.",signals=evidence(keys[1],"나머지도 확인"))
            self.assertEqual((third["ending"],third["reply"],third["suspicion"]),("declined",case["declined"],0))
            fresh = self.start("guide",actor)
            for n in (1,2):
                stop, _ = self.send(fresh,n,"자료는 안 봐도 돼요.","pressure",trigger="안 봐도 돼요",signals=evidence(keys[0],"자료는"))
            self.assertEqual((stop["ending"],stop["checks"]),("stopped",[]))

    def test_tenant_checks_do_not_decide_whether_to_sign(self):
        for guest in ("seorin", "daon"):
            case = episode.GUIDE_CASES[episode.GUIDE_STORIES[guest]]
            for intent, ending in (("commit", "signed"), ("leave", "finished"), ("hold", "held")):
                token = episode.start("haejin", "tenant", guest)["session"]
                groups = case["points"]
                signals = [dict(kind=ids[0], quote="이 자료") for ids in groups.values()]
                check, _ = self.send(token, 1, "이 자료 확인할게요.", signals=signals)
                self.assertEqual((check["checks"], check["suspicion"], check["ending"]), (list(groups), 2, None))
                last, _ = self.send(token, 2, "결정했어요.", intent=intent)
                self.assertEqual(last["ending"], ending)
                if ending == "signed":
                    self.assertEqual(last["aftermath"], case["signed_lesson"])
                self.assertNotIn("timed_out", last)

    def test_provider_refusal_offers_a_prepared_line_without_scoring(self):
        payload = {"output": [{"content": [{"type": "refusal", "refusal": "declined"}]}]}
        with patch("episode.urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
            turn = episode.submit(dict(session=self.start("guide", "yunseo"), turn=1, answer="가계약금은요?"), "model", "test")
        self.assertEqual((turn["prepared"], turn["suspicion"], turn["ending"]), (True, 0, None))


if __name__ == "__main__":
    unittest.main()
