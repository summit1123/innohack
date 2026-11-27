import io
import json
import unittest
from unittest.mock import patch

import episode


class ConsultationTests(unittest.TestCase):
    def start(self, mode="tenant", actor="haejin"):
        return episode.start(actor, mode)["session"]

    def send(self, token, turn, line, reaction="neutral", intent="continue", topics=(), note=""):
        verdict = dict(reply="확인해 볼게요.", reason="상담 대사를 기록했다.", reaction=reaction,
                       intent=intent, topics=list(topics), remember=note)
        payload = dict(session=token, turn=turn, answer=line)
        with patch.object(episode, "evaluate", return_value=verdict) as agent:
            return episode.submit(payload, "", ""), agent.call_count

    def test_two_perspectives_have_independent_stakes(self):
        with self.assertRaises(episode.EpisodeError):
            self.start("guide", "haejin")
        tenant = self.start()
        first, _ = self.send(tenant, 1, "1억은 호가죠?", topics=["price_gap"])
        again, calls = self.send(tenant, 1, "1억은 호가죠?")
        self.assertEqual((first, 0), (again, calls))
        same, _ = self.send(tenant, 2, "전단 금액이 맞죠?", topics=["price_gap"])
        self.assertEqual(same["suspicion"], 1)
        signed, _ = self.send(tenant, 3, "지금 계약할게요.", intent="commit")
        self.assertEqual(signed["ending"], "signed")
        with self.assertRaises(episode.EpisodeError):
            self.send(tenant, 4, "다음 대화")
        guide = self.start("guide", "seorin")
        self.assertEqual(self.send(guide, 1, "안전합니다.", reaction="unsupported")[0]["suspicion"], 1)
        self.assertEqual(self.send(guide, 2, "지금 하세요.", reaction="pressure")[0]["ending"], "stopped")

    def test_agent_memory_outlives_recent_window_but_is_scoped_to_visit(self):
        token = self.start()
        self.send(token, 1, "이삿날은 5월 8일이에요.", note="5월 8일")
        for i in range(2, 6):
            self.send(token, i, "대화 "+str(i), note="없는 사실")
        verdict = dict(reply="5월 8일이라고 하셨어요.", reason="말한 날짜", intent="continue",
                       reaction="neutral", topics=[], remember="")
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
        self.assertEqual(r["ending"], "finished")


if __name__ == "__main__":
    unittest.main()
