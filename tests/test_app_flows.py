"""Regression tests for Stage 1–3 conversation flows in app.py."""

import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class _SessionState(dict):
    """Lightweight dict/attribute stand-in for streamlit.session_state."""

    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


class _DummyContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _load_app_with_stub():
    fake_st = types.ModuleType("streamlit")
    fake_st.session_state = _SessionState()
    fake_st.chat_message = lambda role: _DummyContext()
    fake_st.markdown = MagicMock()
    fake_st.caption = MagicMock()
    fake_st.altair_chart = MagicMock()
    with patch.dict(sys.modules, {"streamlit": fake_st}):
        # Ensure we bind a fresh stub if app was already imported elsewhere
        if "app" in sys.modules:
            app_module = sys.modules["app"]
            app_module.st = fake_st
        else:
            import app as app_module
        return app_module


class TestAppConversationFlows(unittest.TestCase):
    def setUp(self):
        self.app = _load_app_with_stub()
        self.app.st.session_state.clear()
        self.app.initialize_session()

    def test_stage1_guided_flow_uses_zero_gemini_calls(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            self.assertIn("Addition", self.app.generate_reply("1"))
            self.assertIn("first number is **12**", self.app.generate_reply("12"))
            self.assertIn("valid number", self.app.generate_reply("abc").lower())
            self.assertIn("Step-by-step", self.app.generate_reply("8"))
            final = self.app.generate_reply("step-by-step")

        self.assertIn("Step-by-Step Solution", final)
        self.assertIn("**20**", final)
        self.assertEqual(self.app.st.session_state.stage, "choose_operation")
        self.assertEqual(mock_gemini.call_count, 0)

    def test_stage1_direct_answer_and_division_by_zero(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            self.app.generate_reply("division")
            self.app.generate_reply("10")
            blocked = self.app.generate_reply("0")
            self.assertIn("Division by zero", blocked)
            self.assertEqual(self.app.st.session_state.stage, "get_second_number")

            self.app.generate_reply("4")
            direct = self.app.generate_reply("direct")

        self.assertIn("**2.5**", direct)
        self.assertEqual(self.app.st.session_state.stage, "choose_operation")
        self.assertEqual(mock_gemini.call_count, 0)

    def test_stage2_regex_fast_path_uses_zero_gemini_calls(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            for text, expected in [
                ("Calculate 25 plus 35", "**60**"),
                ("Multiply 12 by 8", "**96**"),
                ("Divide 100 by 4", "**25**"),
                ("Subtract 25 from 90", "**65**"),
            ]:
                with self.subTest(text=text):
                    reply = self.app.generate_reply(text)
                    self.assertIn(expected, reply)
                    self.assertNotIn("Gemini AI", reply)

            div0 = self.app.generate_reply("Divide 100 by 0")
            self.assertIn("Cannot divide by zero", div0)

        self.assertEqual(mock_gemini.call_count, 0)

    def test_stage3_gemini_word_problem_and_offer_steps(self):
        mock_gemini = MagicMock(
            return_value={
                "status": "ok",
                "operation": "division",
                "first_number": 48.0,
                "second_number": 6.0,
                "source": "gemini",
            }
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            reply = self.app.generate_reply("Share 48 apples equally among 6 friends")
            self.assertIn("understood via Gemini AI; calculated with Python", reply)
            self.assertIn("`48 ÷ 6` = **8**", reply)
            self.assertEqual(self.app.st.session_state.stage, "offer_steps")

            steps_reply = self.app.generate_reply("yes")

        self.assertIn("Step-by-Step Solution", steps_reply)
        self.assertIn("**8**", steps_reply)
        self.assertEqual(self.app.st.session_state.stage, "choose_operation")
        self.assertEqual(mock_gemini.call_count, 1)

    def test_stage3_offer_steps_no_and_chained_operation(self):
        mock_gemini = MagicMock(
            return_value={
                "status": "ok",
                "operation": "addition",
                "first_number": 25.0,
                "second_number": 35.0,
                "source": "gemini",
            }
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            self.app.generate_reply("What is twenty-five plus thirty-five?")
            declined = self.app.generate_reply("no")
            self.assertIn("No problem", declined)
            self.assertEqual(self.app.st.session_state.stage, "choose_operation")

            # Picking a menu number right after an answer switches to guided flow
            self.app.generate_reply("What is twenty-five plus thirty-five?")
            menu_reply = self.app.generate_reply("1")
            self.assertIn("Addition", menu_reply)
            self.assertEqual(self.app.st.session_state.stage, "get_first_number")

    def test_stage3_division_by_zero_blocked_by_python(self):
        mock_gemini = MagicMock(
            return_value={
                "status": "ok",
                "operation": "division",
                "first_number": 10.0,
                "second_number": 0.0,
                "source": "gemini",
            }
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            reply = self.app.generate_reply("If I split 10 candies among 0 friends")

        self.assertIn("Cannot divide by zero", reply)
        self.assertEqual(self.app.st.session_state.stage, "choose_operation")

    def test_stage3_unsupported_and_not_math_and_errors(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            mock_gemini.return_value = {
                "status": "unsupported",
                "message": "Square roots are not supported yet.",
            }
            unsup = self.app.generate_reply("What is the square root of 144?")
            self.assertIn("Square roots are not supported yet.", unsup)
            self.assertIn("two numbers", unsup)

            mock_gemini.return_value = {
                "status": "not_math",
                "message": "Hi! That looks like a greeting.",
            }
            greet = self.app.generate_reply("Hello there friend")
            self.assertIn("That looks like a greeting.", greet)
            self.assertIn("Addition", greet)

            mock_gemini.return_value = {
                "status": "error",
                "error_type": "timeout",
                "message": "Timed out.",
            }
            err_reply = self.app.generate_reply("What is twenty plus thirty?")
            self.assertIn("Timed out.", err_reply)
            self.assertIn("Addition", err_reply)

    def test_multi_number_hint_on_gemini_error_and_local_fallback(self):
        mock_gemini = MagicMock(
            return_value={
                "status": "error",
                "error_type": "timeout",
                "message": "Timed out.",
            }
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            # Branch 1: Gemini fails on multi-number sentence
            err_multi = self.app.generate_reply("2 + 3 * 4")
            self.assertIn("two numbers", err_multi)

            # Branch 2: Compact 3-number expression in get_first_number bypasses Gemini
            self.app.generate_reply("add")
            self.assertEqual(self.app.st.session_state.stage, "get_first_number")
            local_multi = self.app.generate_reply("1+2+3")
            self.assertIn("two numbers", local_multi)

    def test_not_math_mid_guided_flow_preserves_stage(self):
        mock_gemini = MagicMock(
            return_value={"status": "not_math", "message": "Not a math request."}
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            self.app.generate_reply("add")
            self.assertEqual(self.app.st.session_state.stage, "get_first_number")
            reply = self.app.generate_reply("this is not a number")

        self.assertIn("valid number", reply.lower())
        self.assertEqual(self.app.st.session_state.stage, "get_first_number")

    def test_gemini_interruption_mid_guided_flow(self):
        mock_gemini = MagicMock(
            return_value={
                "status": "ok",
                "operation": "subtraction",
                "first_number": 75.0,
                "second_number": 18.0,
                "source": "gemini",
            }
        )
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            self.app.generate_reply("add")
            reply = self.app.generate_reply("Take 18 out of 75")

        self.assertIn("`75 - 18` = **57**", reply)
        self.assertEqual(self.app.st.session_state.stage, "offer_steps")

    def test_reset_and_clear_chat(self):
        self.app.generate_reply("add")
        self.assertEqual(self.app.st.session_state.stage, "get_first_number")
        reset_reply = self.app.generate_reply("reset")
        self.assertIn("fresh calculation", reset_reply)
        self.assertEqual(self.app.st.session_state.stage, "choose_operation")

        self.app.st.session_state.messages.append({"role": "user", "content": "hi"})
        self.app.clear_chat()
        self.assertEqual(len(self.app.st.session_state.messages), 1)
        self.assertEqual(self.app.st.session_state.messages[0]["role"], "assistant")

    def test_invalid_single_word_operation_uses_zero_gemini_calls(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            reply = self.app.generate_reply("hello")

        self.assertIn("didn't recognize", reply)
        self.assertEqual(mock_gemini.call_count, 0)

    def test_parse_graph_request_supported_forms_and_ranges(self):
        cases = [
            ("plot x^2 - 4", "x^2 - 4", -10.0, 10.0),
            ("graph y = 2x + 3", "y = 2x + 3", -10.0, 10.0),
            ("draw sin(x)", "sin(x)", -10.0, 10.0),
            ("y = x^2", "y = x^2", -10.0, 10.0),
            ("f(x) = x^3", "f(x) = x^3", -10.0, 10.0),
            ("plot sin(x) from -5 to 5", "sin(x)", -5.0, 5.0),
            ("PLOT y = x^2 from 1 to 10", "y = x^2", 1.0, 10.0),
            ("graph 2x + 1 from -1,000 to 1,000", "2x + 1", -1000.0, 1000.0),
        ]
        for text, exp_expr, exp_min, exp_max in cases:
            with self.subTest(text=text):
                parsed = self.app.parse_graph_request(text)
                self.assertEqual(
                    parsed,
                    {"expression": exp_expr, "x_min": exp_min, "x_max": exp_max},
                )

    def test_parse_graph_request_invalid_ranges_and_non_graphs(self):
        # Invalid, reversed, and malformed ranges
        for bad in [
            "plot x^2 from 5 to 2",
            "plot x^2 from 5 to 5",
            "plot x^2 from abc to 5",
            "plot x^2 from 0 to xyz",
            "plot x^2 from 5",
            "plot from -5 to 5",
            "plot x^2 from inf to 5",
        ]:
            with self.subTest(bad=bad):
                parsed = self.app.parse_graph_request(bad)
                self.assertIsNotNone(parsed)
                self.assertIn("error", parsed)

        # Bare commands and Stage 1–3 inputs must NOT be treated as graph requests
        for non_graph in [
            "",
            "plot",
            "plot   ",
            "graph",
            "draw",
            "y = ",
            "graphing calculator",
            "1",
            "Addition",
            "12",
            "yes",
            "no",
            "direct",
            "reset",
            "Calculate 25 plus 35",
            "Subtract 25 from 90",
            "Share 48 apples equally among 6 friends",
            "2 + 3 * 4",
        ]:
            with self.subTest(non_graph=non_graph):
                self.assertIsNone(self.app.parse_graph_request(non_graph))

    def test_graph_routing_uses_zero_gemini_calls_and_returns_structured_response(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            response = self.app.generate_response("plot sin(x) from -5 to 5")
            self.assertIn("Graph of `sin(x)`", response["content"])
            self.assertIsNotNone(response["graph_spec"])
            self.assertEqual(response["graph_spec"]["x_min"], -5.0)
            self.assertEqual(response["graph_spec"]["x_max"], 5.0)
            self.assertEqual(response["graph_spec"]["sample_count"], 201)

            # Backward-compatible string API
            text_only = self.app.generate_reply("plot x^2 - 4")
            self.assertIsInstance(text_only, str)
            self.assertIn("Graph of `x^2 - 4`", text_only)

        self.assertEqual(mock_gemini.call_count, 0)

    def test_graph_history_persistence_rerun_and_clear_chat(self):
        response = self.app.generate_response("plot 1/x from -5 to 5")
        self.app.add_message("user", "plot 1/x from -5 to 5")
        self.app.add_message(
            "assistant",
            response["content"],
            graph_spec=response["graph_spec"],
        )

        # Normal messages keep exact {"role", "content"} shape without extra keys
        user_msg = self.app.st.session_state.messages[-2]
        graph_msg = self.app.st.session_state.messages[-1]
        self.assertEqual(set(user_msg.keys()), {"role", "content"})
        self.assertIn("graph_spec", graph_msg)
        self.assertTrue(graph_msg["graph_spec"]["has_gaps"])

        # Subsequent text message preserves earlier graph in history
        self.app.add_message("user", "Calculate 25 plus 35")
        reply = self.app.generate_reply("Calculate 25 plus 35")
        self.app.add_message("assistant", reply)
        self.assertIn("graph_spec", graph_msg)

        # display_chat_history re-renders saved graphs on Streamlit reruns
        self.app.st.altair_chart.reset_mock()
        self.app.st.caption.reset_mock()
        self.app.display_chat_history()
        self.assertEqual(self.app.st.altair_chart.call_count, 1)
        _, kwargs = self.app.st.altair_chart.call_args
        self.assertEqual(kwargs.get("width"), "stretch")
        caption_texts = " ".join(
            call.args[0] for call in self.app.st.caption.call_args_list
        )
        self.assertIn("Sampled 201 points", caption_texts)
        self.assertIn("discontinuities", caption_texts.lower())

        # reset_calculation_state keeps graph history intact
        self.app.reset_calculation_state()
        self.assertTrue(
            any("graph_spec" in msg for msg in self.app.st.session_state.messages)
        )

        # clear_chat removes graph messages completely
        self.app.clear_chat()
        self.assertEqual(len(self.app.st.session_state.messages), 1)
        self.assertNotIn("graph_spec", self.app.st.session_state.messages[0])

    def test_graph_interrupts_guided_flow_and_handles_invalid_expressions(self):
        mock_gemini = MagicMock()
        with patch.object(self.app, "parse_with_gemini", mock_gemini):
            # Enter guided flow first
            self.app.generate_reply("add")
            self.assertEqual(self.app.st.session_state.stage, "get_first_number")

            # Seed an earlier message to verify history is preserved
            self.app.add_message("assistant", "earlier note")
            prior_count = len(self.app.st.session_state.messages)

            # Graph request interrupts guided flow and resets stage
            response = self.app.generate_response("plot x^2 - 4")
            self.assertIsNotNone(response["graph_spec"])
            self.assertEqual(self.app.st.session_state.stage, "choose_operation")
            self.assertEqual(len(self.app.st.session_state.messages), prior_count)

            # Invalid & malicious graph expressions fail cleanly with graph_spec=None
            self.app.generate_reply("multiply")
            self.assertEqual(self.app.st.session_state.stage, "get_first_number")
            for bad in [
                "plot eval('x')",
                "plot __import__('os')",
                "plot x # comment",
                "plot sqrt(x) from -10 to -1",
                "plot x^2 from 5 to 2",
            ]:
                with self.subTest(bad=bad):
                    bad_resp = self.app.generate_response(bad)
                    self.assertIsNone(bad_resp["graph_spec"])
                    self.assertIsInstance(bad_resp["content"], str)
                    self.assertEqual(self.app.st.session_state.stage, "choose_operation")

        self.assertEqual(mock_gemini.call_count, 0)


if __name__ == "__main__":
    unittest.main()
