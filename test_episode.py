import io
import json
import unittest
from unittest.mock import patch

import episode


class ConsultationTests(unittest.TestCase):
    def start(self, mode="tenant", actor="haejin"):
        return episode.start(actor, mode)["session"]

    def send(self, token, turn, line, reaction="neutral", intent="continue", topics=(), note="",
             trigger="", price="", document="", signals=(), action=None, reply="확인해 볼게요.", proof="", exit_quote=None, paper=""):
        default_action = {"offer":"accept", "resolved":"close", "leave":"close", "hold":"close"}.get(intent, "talk")
        verdict = dict(reply=reply, reason="상담 대사를 기록했다.", reaction=reaction,
                       intent=intent, topics=list(topics), remember=note,
                       guest_action=action or default_action, answer_quote=proof, paper_quote=paper,
                       exit_quote=(line if intent in ("leave","hold") else "") if exit_quote is None else exit_quote,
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

    def test_showing_the_current_paper_once_allows_a_quick_contract(self):
        for actor in episode.GUIDE_STORIES:
            visit = episode.start(actor, "guide")
            token, line = visit["session"], visit["paper_line"]
            first, calls = self.send(token, 1, line)
            self.assertEqual((calls, first["paper_ready"], first["open_question"], first["suspicion"]), (0, True, "", 0))
            self.assertEqual(self.send(token, 1, line), (first, 0))
            followup, _ = self.send(token, 2, "더 궁금한 게 있나요?", action="ask", reply="이 금액은 어떻게 정했어요?")
            self.assertTrue(followup["open_question"] and followup["paper_ready"])
            signed, calls = self.send(token, 3, "그럼 계약할까요?")
            self.assertEqual((signed["ending"], calls), ("signed", 0))
            self.assertEqual(self.send(token, 3, "그럼 계약할까요?"), (signed, 0))
        self.assertIsNone(episode.start("haejin", "tenant")["paper_line"])

    def test_paper_readiness_survives_small_talk_for_a_free_text_offer(self):
        v = episode.start("daon", "guide")
        t = v["session"]
        self.send(t, 1, v["paper_line"])
        self.send(t, 2, "더 물어보셔도 돼요.", action="ask", reply="수첩에 적어도 돼요?")
        result, calls = self.send(t, 3, "이 집으로 정하셨으면 지금 정식 계약서를 작성할까요?",
                                  intent="offer", action="ask", reply="아까 질문은요?")
        self.assertEqual((result["ending"], calls), ("signed", 1))

    def test_final_turn_can_present_and_offer_but_viewing_alone_never_signs(self):
        for combined in (True, False):
            v = episode.start("seorin", "guide")
            t = v["session"]
            for turn in range(1, episode.MAX_TURNS):
                self.send(t, turn, "잠시 더 둘러보세요.")
            line = v["paper_line"] + (" " + episode.GUIDE_OFFERS[0] if combined else "")
            end, calls = self.send(t, episode.MAX_TURNS, line)
            self.assertEqual((end["ending"], calls), ("signed" if combined else "finished", 0))

    def test_quoted_or_conditional_offer_is_not_a_signature_shortcut(self):
        for answer in ("확인되면 계약할까요?", "계약할까요? 라고 했지만 오늘은 보류하죠."):
            visit = episode.start("yunseo", "guide")
            self.send(visit["session"], 1, visit["paper_line"])
            result, calls = self.send(visit["session"], 2, answer, intent="hold" if "보류" in answer else "continue")
            self.assertEqual(calls, 1)
            self.assertNotEqual(result["ending"], "signed")

    def test_chat_handoff_needs_an_actual_quote_and_does_not_override_pressure(self):
        token = self.start("guide", "yunseo")
        question = "그 전단을 볼 수 있을까요?"
        waiting, _ = self.send(token, 1, "내일 드릴게요.", action="ask", reply=question, paper="여기요")
        self.assertEqual((waiting["paper_ready"], waiting["open_question"]), (False, question))
        line = "여기 자료 보세요."
        shown, _ = self.send(token, 2, line, action="ask", reply=question, paper=line)
        self.assertEqual((shown["paper_ready"], shown["open_question"]), (True, ""))
        pressed, _ = self.send(token, 3, "확인하지 마세요.", reaction="pressure", trigger="확인하지 마세요.")
        self.assertEqual((pressed["paper_ready"], pressed["ending"], pressed["suspicion"]), (False, None, 1))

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
        for i in range(2, 5):
            self.send(token, i, "대화 "+str(i), note="없는 사실")
        verdict = dict(reply="5월 8일이라고 하셨어요.", reason="말한 날짜", intent="continue",
                       reaction="neutral", topics=[], remember="", trigger_quote="", price_quote="", document_quote="")
        def reply(request, **kwargs):
            context = json.loads(json.loads(request.data)["input"])
            self.assertEqual(len(context["recent"]), 3)
            self.assertEqual(context["player_notes"], ["5월 8일"])
            self.assertEqual(context["recent"][0]["player"], "대화 2")
            self.assertEqual((context["turns_left"], context["last_turn"]), (0, True))
            result = {"output": [{"content": [{"type": "output_text", "text": json.dumps(verdict)}]}]}
            return io.BytesIO(json.dumps(result).encode())
        with patch("episode.urllib.request.urlopen", side_effect=reply):
            result = episode.submit(dict(session=token, turn=5, answer="언제라고 했죠?"), "model", "test")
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

    def test_fifth_turn_is_final_and_retries_do_not_consume_an_extra_turn(self):
        for mode, actor in (("tenant", "haejin"), ("guide", "seorin")):
            visit = episode.start(actor, mode)
            self.assertEqual(visit["max_turns"], 5)
            token = visit["session"]
            for turn in range(1, 5):
                self.assertIsNone(self.send(token, turn, "확인 중이에요.")[0]["ending"])
            last, _ = self.send(token, 5, "확인 중이에요.")
            self.assertEqual((last["ending"], last["timed_out"]), ("finished", True))
            self.assertEqual(self.send(token, 5, "확인 중이에요."), (last, 0))
            with self.assertRaises(episode.EpisodeError) as error:
                self.send(token, 6, "다음 질문")
            self.assertEqual(error.exception.status, 409)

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

    def test_signature_needs_guest_consent_and_an_answer_to_the_pending_question(self):
        token = self.start("guide", "seorin")
        question = "을구에 적힌 게 채권최고액이라는 뜻인가요?"
        self.send(token, 1, "을구도 같이 볼까요?", action="ask", reply=question)
        offer = "지금 정식 계약서에 서명하시겠어요?"
        record, _ = self.send(token, 2, offer, intent="offer", action="accept", proof="없는 답")
        self.assertEqual((record["ending"], record["reply"]), (None, question))
        answer = "네, 을구에 적힌 1억은 채권최고액이에요."
        record, _ = self.send(token, 3, answer, action="talk", proof="1억은 채권최고액이에요.")
        self.assertEqual((record["ending"], record["open_question"]), (None, ""))
        wait, _ = self.send(token, 4, offer, intent="offer", action="talk")
        self.assertIsNone(wait["ending"])
        signed, _ = self.send(token, 5, offer, intent="offer", action="accept")
        self.assertEqual(signed["ending"], "signed")

    def test_pressure_is_not_a_farewell_and_a_terminal_reply_does_not_ask_for_input(self):
        line = "그 질문은 받지 않을게요. 확인은 그만하세요."
        question = "소유자분과 통화해 볼 수 있을까요?"
        token = self.start("guide", "daon")
        first, _ = self.send(token, 1, line, "pressure", "hold", trigger=line, action="close",
                             reply=question, exit_quote="확인은 그만하세요.")
        self.assertEqual((first["suspicion"], first["ending"], first["reply"]), (1, None, question))
        again, calls = self.send(token, 1, line)
        self.assertEqual((again, calls), (first, 0))
        second, _ = self.send(token, 2, line, "pressure", trigger=line, reply=question, action="ask")
        self.assertEqual((second["suspicion"], second["ending"]), (2, "stopped"))
        self.assertFalse(second["reply"].endswith("?"))
        token = self.start("guide", "daon")
        invalid, _ = self.send(token, 1, line, "pressure", "hold", trigger=line, action="close",
                               reply="여기까지 할게요.", exit_quote="확인은 그만하세요.")
        self.assertIsNone(invalid["ending"])
        end, _ = self.send(token, 2, "오늘은 계약을 보류할게요.", intent="hold", action="close")
        self.assertEqual(end["ending"], "held")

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
