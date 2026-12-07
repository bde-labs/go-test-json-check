import unittest
from pathlib import Path

from go_test_json_check.cli import run


class CheckTests(unittest.TestCase):
    def check_data(self, data, expected):
        self.assertEqual(run(["prog", "path"], lambda path: data), expected)

    def check_error(self, error, expected, path="path"):
        def reader(given):
            self.assertEqual(given, path)
            raise error
        self.assertEqual(run(["prog", path], reader), expected)

    def test_usage_missing_arg(self):
        self.assertEqual(run(['prog'], lambda path: b""), (2, '', 'usage: go-test-json-check <path>\n'))

    def test_usage_extra_arg(self):
        self.assertEqual(run(['prog', 'path', 'extra'], lambda path: b""), (2, '', 'usage: go-test-json-check <path>\n'))

    def test_usage_non_string(self):
        self.assertEqual(run(['prog', 1], lambda path: b""), (2, '', 'usage: go-test-json-check <path>\n'))

    def test_not_found(self):
        self.check_error(FileNotFoundError(), (2, '', 'not-found\n'))

    def test_empty_path_not_found(self):
        self.check_error(FileNotFoundError(), (2, '', 'not-found\n'), path="")

    def test_not_readable_valueerror(self):
        self.check_error(ValueError(), (2, '', 'not-readable\n'))

    def test_not_file(self):
        self.check_error(IsADirectoryError(), (2, '', 'not-file\n'))

    def test_not_readable_permission(self):
        self.check_error(PermissionError(), (2, '', 'not-readable\n'))

    def test_not_readable_oserror(self):
        self.check_error(OSError(), (2, '', 'not-readable\n'))

    def test_not_readable_non_bytes(self):
        self.check_data("text", (2, '', 'not-readable\n'))

    def test_empty_file(self):
        self.check_data(b'', (1, 'fail: empty-file\n', ''))

    def test_not_utf8(self):
        self.check_data(b'\xff', (1, 'fail: not-utf8\n', ''))

    def test_blank_only_newline(self):
        self.check_data(b'\n', (1, 'fail: line 1: blank-line\n', ''))

    def test_blank_spaces(self):
        self.check_data(b' \t\n', (1, 'fail: line 1: blank-line\n', ''))

    def test_bom_only(self):
        self.check_data(b'\xef\xbb\xbf', (1, 'fail: line 1: not-json\n', ''))

    def test_bom_prefixed_object(self):
        self.check_data(b'\xef\xbb\xbf{"Action":"start"}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_crlf_ok(self):
        self.check_data(b'{"Action":"start"}\r\n', (0, 'ok\n', ''))

    def test_cr_splits_two_events(self):
        self.check_data(b'{"Action":"start"}\r{"Action":"run"}\n', (0, 'ok\n', ''))

    def test_u2028_does_not_split_events(self):
        self.check_data(b'{"Action":"start"}\xe2\x80\xa8{"Action":"run"}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_u0085_and_unicode_separators_in_output_ok(self):
        self.check_data(
            (
                '{"Action":"start"}\n'
                '{"Action":"output","Output":"before\u0085mid\u2028end\u2029"}\r\n'
            ).encode("utf-8"),
            (0, 'ok\n', ''),
        )

    def test_trailing_newline_ok(self):
        self.check_data(b'{"Action":"start"}\n', (0, 'ok\n', ''))

    def test_second_line_blank(self):
        self.check_data(b'{"Action":"start"}\n\n', (1, 'fail: line 2: blank-line\n', ''))

    def test_not_json_prose(self):
        self.check_data(b'nope\n', (1, 'fail: line 1: not-json\n', ''))

    def test_not_json_trailing_comma(self):
        self.check_data(b'{"Action":"start",}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_not_json_nan(self):
        self.check_data(b'{"Action":"start","Elapsed":NaN}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_not_json_infinity(self):
        self.check_data(b'{"Action":"start","Elapsed":Infinity}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_not_json_negative_infinity(self):
        self.check_data(b'{"Action":"start","Elapsed":-Infinity}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_not_object_array(self):
        self.check_data(b'[]\n', (1, 'fail: line 1: not-object\n', ''))

    def test_not_object_null(self):
        self.check_data(b'null\n', (1, 'fail: line 1: not-object\n', ''))

    def test_not_object_string(self):
        self.check_data(b'"x"\n', (1, 'fail: line 1: not-object\n', ''))

    def test_not_object_number(self):
        self.check_data(b'1\n', (1, 'fail: line 1: not-object\n', ''))

    def test_not_object_bool(self):
        self.check_data(b'true\n', (1, 'fail: line 1: not-object\n', ''))

    def test_duplicate_key(self):
        self.check_data(b'{"Action":"start","Action":"run"}\n', (1, 'fail: line 1: duplicate-key: "Action"\n', ''))

    def test_duplicate_before_unknown(self):
        self.check_data(b'{"Nope":1,"Action":"start","Action":"run"}\n', (1, 'fail: line 1: duplicate-key: "Action"\n', ''))

    def test_nested_duplicate(self):
        self.check_data(b'{"Action":{"a":1,"a":2}}\n', (1, 'fail: line 1: duplicate-key: "a"\n', ''))

    def test_duplicate_trailing_not_json(self):
        self.check_data(b'{"Action":"start","Action":"run"} trailing\n', (1, 'fail: line 1: not-json\n', ''))

    def test_nested_duplicate_then_nan_not_json(self):
        self.check_data(b'{"a":{"x":1,"x":2},"b":NaN}\n', (1, 'fail: line 1: not-json\n', ''))

    def test_duplicate_truncated_array_not_json(self):
        self.check_data(b'[{"a":1,"a":2},\n', (1, 'fail: line 1: not-json\n', ''))

    def test_nested_duplicate_bottom_up(self):
        self.check_data(b'{"b":1,"b":{"x":1,"x":2}}\n', (1, 'fail: line 1: duplicate-key: "x"\n', ''))

    def test_unknown_key_document_order(self):
        self.check_data(b'{"b":1,"a":2,"Action":"start"}\n', (1, 'fail: line 1: unknown-key: "b"\n', ''))

    def test_unknown_key_escaped(self):
        self.check_data(b'{"Action":"start","a\\"b":1}\n', (1, 'fail: line 1: unknown-key: "a\\"b"\n', ''))

    def test_missing_action(self):
        self.check_data(b'{"Time":"2026-01-02T03:04:05Z"}\n', (1, 'fail: line 1: missing-action\n', ''))

    def test_missing_action_before_bad_time(self):
        self.check_data(b'{"Time":1}\n', (1, 'fail: line 1: missing-action\n', ''))

    def test_action_not_string(self):
        self.check_data(b'{"Action":1}\n', (1, 'fail: line 1: action-not-string\n', ''))

    def test_action_unknown(self):
        self.check_data(b'{"Action":"name"}\n', (1, 'fail: line 1: action-unknown\n', ''))

    def test_action_unknown_before_bad_time(self):
        self.check_data(b'{"Action":"name","Time":"nope"}\n', (1, 'fail: line 1: action-unknown\n', ''))

    def test_time_not_string(self):
        self.check_data(b'{"Action":"start","Time":1}\n', (1, 'fail: line 1: time-not-string\n', ''))

    def test_time_absent_ok(self):
        self.check_data(b'{"Action":"start"}\n', (0, 'ok\n', ''))

    def test_time_z_ok(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05Z"}\n', (0, 'ok\n', ''))

    def test_time_fraction_1_ok(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.1Z"}\n', (0, 'ok\n', ''))

    def test_time_fraction_9_ok(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.123456789Z"}\n', (0, 'ok\n', ''))

    def test_time_plus_offset_ok(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05+00:00"}\n', (0, 'ok\n', ''))

    def test_time_minus_offset_ok(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.1-05:30"}\n', (0, 'ok\n', ''))

    def test_time_leap_day_ok(self):
        self.check_data(b'{"Action":"start","Time":"2024-02-29T00:00:00Z"}\n', (0, 'ok\n', ''))

    def test_time_year_min_ok(self):
        self.check_data(b'{"Action":"start","Time":"0001-01-01T00:00:00Z"}\n', (0, 'ok\n', ''))

    def test_time_year_max_ok(self):
        self.check_data(b'{"Action":"start","Time":"9999-12-31T23:59:59.9Z"}\n', (0, 'ok\n', ''))

    def test_bad_time_compact(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T030405"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_compact_z(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T030405Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_hour_minute(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T0304"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_comma(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05,123"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_missing_second(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04.5"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_hour_fraction(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03.5"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_x_and_hour_offset(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02X03:04:05+02"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_offset_seconds(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05+010203"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_offset_fraction(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.1+01:02:03.1"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_lower_t(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02t03:04:05Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_space(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02 03:04:05Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_compact_date(self):
        self.check_data(b'{"Action":"start","Time":"20260102T00:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_week_date(self):
        self.check_data(b'{"Action":"start","Time":"2026-W01-2T00:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_ten_digits(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.1234567890Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_lower_z(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_unicode_digit(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.123456\xd9\xa7Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_bare_dot(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05."}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_dot_z(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05.Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_hour_24(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T24:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_leap_second(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T23:59:60Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_feb_31(self):
        self.check_data(b'{"Action":"start","Time":"2026-02-31T00:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_year_zero(self):
        self.check_data(b'{"Action":"start","Time":"0000-01-01T00:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_offset_hour_24(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05+24:00"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_bad_time_offset_minute_60(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T03:04:05+00:60"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_package_not_string(self):
        self.check_data(b'{"Action":"start","Package":1}\n', (1, 'fail: line 1: package-not-string\n', ''))

    def test_test_not_string(self):
        self.check_data(b'{"Action":"start","Test":1}\n', (1, 'fail: line 1: test-not-string\n', ''))

    def test_package_empty_ok(self):
        self.check_data(b'{"Action":"start","Package":""}\n', (0, 'ok\n', ''))

    def test_test_empty_ok(self):
        self.check_data(b'{"Action":"start","Test":""}\n', (0, 'ok\n', ''))

    def test_elapsed_true(self):
        self.check_data(b'{"Action":"start","Elapsed":true}\n', (1, 'fail: line 1: elapsed-not-number\n', ''))

    def test_elapsed_false(self):
        self.check_data(b'{"Action":"start","Elapsed":false}\n', (1, 'fail: line 1: elapsed-not-number\n', ''))

    def test_elapsed_string(self):
        self.check_data(b'{"Action":"start","Elapsed":"1"}\n', (1, 'fail: line 1: elapsed-not-number\n', ''))

    def test_elapsed_not_finite(self):
        self.check_data(b'{"Action":"start","Elapsed":1e309}\n', (1, 'fail: line 1: elapsed-not-finite\n', ''))

    def test_elapsed_negative_ok(self):
        self.check_data(b'{"Action":"start","Elapsed":-1}\n', (0, 'ok\n', ''))

    def test_elapsed_zero_ok(self):
        self.check_data(b'{"Action":"start","Elapsed":0}\n', (0, 'ok\n', ''))

    def test_elapsed_big_int_ok(self):
        self.check_data(b'{"Action":"start","Elapsed":99999999999999999999}\n', (0, 'ok\n', ''))

    def test_elapsed_before_later_type(self):
        self.check_data(b'{"Action":"start","Elapsed":1e309,"Output":1}\n', (1, 'fail: line 1: elapsed-not-finite\n', ''))

    def test_output_not_string(self):
        self.check_data(b'{"Action":"output","Output":1}\n', (1, 'fail: line 1: output-not-string\n', ''))

    def test_output_type_not_string_before_cross(self):
        self.check_data(b'{"Action":"start","OutputType":1}\n', (1, 'fail: line 1: output-type-not-string\n', ''))

    def test_failed_build_not_string(self):
        self.check_data(b'{"Action":"fail","FailedBuild":1}\n', (1, 'fail: line 1: failed-build-not-string\n', ''))

    def test_key_not_string(self):
        self.check_data(b'{"Action":"attr","Key":1}\n', (1, 'fail: line 1: key-not-string\n', ''))

    def test_value_not_string(self):
        self.check_data(b'{"Action":"attr","Value":1}\n', (1, 'fail: line 1: value-not-string\n', ''))

    def test_path_not_string(self):
        self.check_data(b'{"Action":"artifacts","Path":1}\n', (1, 'fail: line 1: path-not-string\n', ''))

    def test_output_not_allowed(self):
        self.check_data(b'{"Action":"start","Output":"x"}\n', (1, 'fail: line 1: output-not-allowed\n', ''))

    def test_output_required(self):
        self.check_data(b'{"Action":"output"}\n', (1, 'fail: line 1: output-required\n', ''))

    def test_output_type_not_allowed(self):
        self.check_data(b'{"Action":"start","OutputType":"frame"}\n', (1, 'fail: line 1: output-type-not-allowed\n', ''))

    def test_output_type_unknown_empty(self):
        self.check_data(b'{"Action":"output","Output":"x","OutputType":""}\n', (1, 'fail: line 1: output-type-unknown\n', ''))

    def test_output_type_unknown_word(self):
        self.check_data(b'{"Action":"output","Output":"x","OutputType":"nope"}\n', (1, 'fail: line 1: output-type-unknown\n', ''))

    def test_output_frame_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"output","Output":"x","OutputType":"frame"}\n', (0, 'ok\n', ''))

    def test_output_error_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"output","Output":"x","OutputType":"error"}\n', (0, 'ok\n', ''))

    def test_output_error_continue_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"output","Output":"","OutputType":"error-continue"}\n', (0, 'ok\n', ''))

    def test_output_type_optional_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"output","Output":"x"}\n', (0, 'ok\n', ''))

    def test_failed_build_not_allowed(self):
        self.check_data(b'{"Action":"start","FailedBuild":"pkg"}\n', (1, 'fail: line 1: failed-build-not-allowed\n', ''))

    def test_failed_build_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"fail","FailedBuild":"pkg"}\n', (0, 'ok\n', ''))

    def test_fail_without_elapsed_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"fail"}\n', (0, 'ok\n', ''))

    def test_pass_without_elapsed_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"pass"}\n', (0, 'ok\n', ''))

    def test_key_not_allowed(self):
        self.check_data(b'{"Action":"start","Key":"k"}\n', (1, 'fail: line 1: key-not-allowed\n', ''))

    def test_value_not_allowed(self):
        self.check_data(b'{"Action":"start","Value":"v"}\n', (1, 'fail: line 1: value-not-allowed\n', ''))

    def test_path_not_allowed(self):
        self.check_data(b'{"Action":"start","Path":"p"}\n', (1, 'fail: line 1: path-not-allowed\n', ''))

    def test_attr_no_key_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"attr"}\n', (0, 'ok\n', ''))

    def test_attr_key_only_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"attr","Key":""}\n', (0, 'ok\n', ''))

    def test_attr_value_only_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"attr","Value":""}\n', (0, 'ok\n', ''))

    def test_artifacts_no_path_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"artifacts"}\n', (0, 'ok\n', ''))

    def test_artifacts_path_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"artifacts","Path":"out"}\n', (0, 'ok\n', ''))

    def test_benchmark_pause_line_1(self):
        self.check_data(b'{"Action":"pause","Test":"BenchmarkAdd"}\n', (1, 'fail: line 1: benchmark-pause\n', ''))

    def test_benchmark_pause_line_2(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"pause","Test":"Benchmark"}\n', (1, 'fail: line 2: benchmark-pause\n', ''))

    def test_benchmark_add_pause_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"pause","Test":"benchmarkAdd"}\n', (0, 'ok\n', ''))

    def test_benchmark_pass_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"pass","Test":"BenchmarkAdd"}\n', (0, 'ok\n', ''))

    def test_first_not_start(self):
        self.check_data(b'{"Action":"run"}\n', (1, 'fail: line 1: first-not-start\n', ''))

    def test_later_start_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"start"}\n', (0, 'ok\n', ''))

    def test_stop_at_first(self):
        self.check_data(b'{"Action":"start"}\nnope\n{"Action":"run"}\n', (1, 'fail: line 2: not-json\n', ''))

    def test_skip_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"skip"}\n', (0, 'ok\n', ''))

    def test_cont_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"cont"}\n', (0, 'ok\n', ''))

    def test_bench_ok(self):
        self.check_data(b'{"Action":"start"}\n{"Action":"bench"}\n', (0, 'ok\n', ''))

    def test_clean_sample(self):
        self.check_data(Path("samples/clean.json").read_bytes(), (0, 'ok\n', ''))

    def test_bad_sample(self):
        self.check_data(Path("samples/bad.json").read_bytes(), (1, 'fail: line 1: action-unknown\n', ''))

    def test_bad_time_hour_24_fractional(self):
        self.check_data(b'{"Action":"start","Time":"2026-01-02T24:00:00.000Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_good_time_leap_day(self):
        self.check_data(b'{"Action":"start","Time":"2024-02-29T23:59:59.999999999+00:00"}\n', (0, 'ok\n', ''))

    def test_bad_time_non_leap_day(self):
        self.check_data(b'{"Action":"start","Time":"2026-02-29T00:00:00Z"}\n', (1, 'fail: line 1: bad-time\n', ''))

    def test_pyproject_restricts_package_discovery(self):
        import os
        pyproject = Path(__file__).resolve().parent.parent / 'pyproject.toml'
        text = pyproject.read_text(encoding='utf-8')
        self.assertIn('[tool.setuptools.packages.find]', text)
        self.assertIn('include = ["go_test_json_check*"]', text)
        try:
            from setuptools.config.pyprojecttoml import apply_configuration
            from setuptools.dist import Distribution
        except ImportError:
            return
        dist = Distribution({'name': 'go-test-json-check'})
        old_cwd = Path.cwd()
        try:
            os.chdir(pyproject.parent)
            apply_configuration(dist, pyproject)
            self.assertEqual(dist.packages, ['go_test_json_check'])
        finally:
            os.chdir(old_cwd)

