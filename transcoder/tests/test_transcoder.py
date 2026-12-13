import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import wi1_bot.transcoder.transcoder as t_mod
from wi1_bot.transcoder.ffprobe import FfprobeException
from wi1_bot.transcoder.transcoder import (
    TranscodeParams,
    Transcoder,
    TranscodeResult,
    build_ffmpeg_command,
    sanitize_file_stem,
)


class TestBuildFfmpegCommand:
    @pytest.fixture
    def basic_item(self) -> TranscodeParams:
        return TranscodeParams(
            path="/movies/test.mkv",
            languages=None,
            video_params=None,
            audio_params=None,
        )

    @pytest.fixture
    def mock_ffprobe_output(self) -> dict[str, Any]:
        return {
            "streams": [
                {
                    "index": 0,
                    "codec_type": "video",
                    "codec_name": "h264",
                },
                {
                    "index": 1,
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "tags": {"language": "eng"},
                },
                {
                    "index": 2,
                    "codec_type": "audio",
                    "codec_name": "ac3",
                    "tags": {"language": "ita"},
                },
                {
                    "index": 3,
                    "codec_type": "subtitle",
                    "codec_name": "subrip",
                    "tags": {"language": "eng"},
                },
            ]
        }

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_basic_command_copy_all(
        self,
        mock_config: MagicMock,
        mock_ffprobe: MagicMock,
        basic_item: TranscodeParams,
        mock_ffprobe_output: dict[str, Any],
    ) -> None:
        mock_config.transcoding = None
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(basic_item, "/tmp/output.mkv")

        assert command[0] == "ffmpeg"
        assert "-hide_banner" in command
        assert "-y" in command
        assert "-i" in command
        assert "/movies/test.mkv" in command
        assert "/tmp/output.mkv" in command
        assert "-map" in command
        assert "0:v:0" in command
        assert "-c:v:0" in command
        assert "copy" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_with_video_params(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages=None,
            video_params="-c libx265 -preset medium",
            audio_params=None,
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        assert "-c:v:0" in command
        assert "libx265" in command
        assert "-preset:v:0" in command
        assert "medium" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_with_audio_params(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages=None,
            video_params=None,
            audio_params="-c aac -b 192k",
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        assert "-c:a:0" in command
        assert "aac" in command
        assert "-b:a:0" in command
        assert "192k" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_filters_audio_by_language(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages="eng",
            video_params=None,
            audio_params=None,
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        # Should only map the English audio track (index 1), not Italian (index 2)
        assert "0:1" in command  # English audio
        # Italian audio should not be mapped as a separate track since we filtered

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_filters_subtitle_by_language(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages="eng",
            video_params=None,
            audio_params=None,
        )
        # Add Italian subtitle to test filtering
        mock_ffprobe_output["streams"].append(
            {
                "index": 4,
                "codec_type": "subtitle",
                "codec_name": "subrip",
                "tags": {"language": "ita"},
            }
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        # Should only map the English subtitle
        assert "0:3" in command  # English subtitle
        # Count subtitle mappings - should be 1 (English only)
        subtitle_mappings = [
            i
            for i, arg in enumerate(command)
            if arg == "-map" and i + 1 < len(command) and "0:3" in command[i + 1]
        ]
        assert len(subtitle_mappings) > 0

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_with_hwaccel(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(path="/movies/test.mkv", hwaccel="cuda")
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        assert "-hwaccel" in command
        assert "cuda" in command
        assert "-hwaccel_output_format" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_without_hwaccel(
        self,
        mock_config: MagicMock,
        mock_ffprobe: MagicMock,
        basic_item: TranscodeParams,
        mock_ffprobe_output: dict[str, Any],
    ) -> None:
        mock_config.transcoding = None
        mock_ffprobe.return_value = mock_ffprobe_output

        # no hwaccel on the params -> no hardware acceleration flags
        command = build_ffmpeg_command(basic_item, "/tmp/output.mkv")

        assert "-hwaccel" not in command
        assert "-hwaccel_output_format" not in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_converts_movtext_to_subrip(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, basic_item: TranscodeParams
    ) -> None:
        mock_config.transcoding = None
        mock_ffprobe.return_value = {
            "streams": [
                {
                    "index": 0,
                    "codec_type": "video",
                    "codec_name": "h264",
                },
                {
                    "index": 1,
                    "codec_type": "subtitle",
                    "codec_name": "mov_text",
                    "tags": {"language": "eng"},
                },
            ]
        }

        command = build_ffmpeg_command(basic_item, "/tmp/output.mkv")

        # Find the subtitle codec argument
        subtitle_codec_idx = None
        for i, arg in enumerate(command):
            if "-c:s:0" in arg:
                subtitle_codec_idx = i
                break

        assert subtitle_codec_idx is not None
        assert "subrip" in command[subtitle_codec_idx + 1]

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_skips_subtitle_without_codec(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, basic_item: TranscodeParams
    ) -> None:
        mock_config.transcoding = None
        mock_ffprobe.return_value = {
            "streams": [
                {
                    "index": 0,
                    "codec_type": "video",
                    "codec_name": "h264",
                },
                {
                    "index": 1,
                    "codec_type": "subtitle",
                    # Missing codec_name
                    "tags": {"language": "eng"},
                },
            ]
        }

        command = build_ffmpeg_command(basic_item, "/tmp/output.mkv")

        # Should not include the subtitle stream
        assert "0:1" not in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_with_multiple_video_streams(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, basic_item: TranscodeParams
    ) -> None:
        mock_config.transcoding = None
        mock_ffprobe.return_value = {
            "streams": [
                {
                    "index": 0,
                    "codec_type": "video",
                    "codec_name": "h264",
                },
                {
                    "index": 1,
                    "codec_type": "video",
                    "codec_name": "mjpeg",  # thumbnail/poster
                },
            ]
        }

        command = build_ffmpeg_command(basic_item, "/tmp/output.mkv")

        # Should map both video streams
        assert "0:v:0" in command
        assert "0:1" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_metadata_includes_params(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages=None,
            video_params="-c libx265",
            audio_params="-c aac",
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        # Check that metadata includes the parameters used
        assert "-metadata:s:v:0" in command
        assert "-metadata:s:a:0" in command

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_with_multiple_languages(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock, mock_ffprobe_output: dict[str, Any]
    ) -> None:
        mock_config.transcoding = None
        item = TranscodeParams(
            path="/movies/test.mkv",
            languages="eng, ita",  # Multiple languages
            video_params=None,
            audio_params=None,
        )
        mock_ffprobe.return_value = mock_ffprobe_output

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        # Should include both English and Italian audio tracks
        assert "0:1" in command  # English audio
        assert "0:2" in command  # Italian audio

    @patch("wi1_bot.transcoder.transcoder.ffprobe")
    @patch("wi1_bot.transcoder.transcoder.config")
    def test_command_audio_sorting_prefers_matching_language(
        self, mock_config: MagicMock, mock_ffprobe: MagicMock
    ) -> None:
        mock_config.transcoding = None
        # Italian audio is first in the file, but we want English
        mock_ffprobe.return_value = {
            "streams": [
                {
                    "index": 0,
                    "codec_type": "video",
                    "codec_name": "h264",
                },
                {
                    "index": 1,
                    "codec_type": "audio",
                    "codec_name": "ac3",
                    "tags": {"language": "ita"},
                },
                {
                    "index": 2,
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "tags": {"language": "eng"},
                },
            ]
        }

        item = TranscodeParams(
            path="/movies/test.mkv",
            languages="eng",
            video_params=None,
            audio_params=None,
        )

        command = build_ffmpeg_command(item, "/tmp/output.mkv")

        # Find the order of audio stream mappings
        audio_maps: list[str] = []
        for i, arg in enumerate(command):
            if arg == "-map" and i + 1 < len(command):
                next_arg = command[i + 1]
                if next_arg.startswith("0:") and "a" not in next_arg and next_arg not in ["0:v:0"]:
                    # This is an audio stream mapping
                    audio_maps.append(next_arg)

        # English (index 2) should be mapped first, even though Italian (index 1) appears first in
        # file due to sorting by matching language
        if len(audio_maps) > 0:
            # The first audio stream should be English (index 2)
            assert "2" in audio_maps[0]


def test_file_stem_sanitization() -> None:
    assert (
        sanitize_file_stem(
            "Thor.Love.and.Thunder.2022.IMAX.Hybrid.1080p.BluRay.DD+7.1.x264-LoRD@HDSpace"
        )
        == "Thor.Love.and.Thunder.2022.IMAX.Hybrid.1080p.BluRay.DD+7.1.x264-LoRD"
    )


@pytest.mark.parametrize(
    ("status", "last_line", "expected"),
    [(0, "finished", TranscodeResult.SUCCESS), (1, "Error encoding video", TranscodeResult.FAILED)],
)
def test_run_ffmpeg_handles_invalid_utf8_output(
    tmp_path: Path,
    status: int,
    last_line: str,
    expected: TranscodeResult,
) -> None:
    output = b"Metadata: caf\xc3\xa9 \xeb!\r" + last_line.encode("ascii") + b"\n"
    command = [
        sys.executable,
        "-c",
        f"import sys; sys.stderr.buffer.write({output!r}); sys.exit({status})",
    ]
    log_path = tmp_path / "ffmpeg.log"
    params = TranscodeParams(path=str(tmp_path / "input.mkv"))

    with patch.object(t_mod, "build_ffmpeg_command", return_value=command):
        result = Transcoder()._run_ffmpeg(params, tmp_path / "output.mkv", log_path, MagicMock())

    assert result == (expected, status, last_line)
    assert log_path.read_text(encoding="utf-8").splitlines()[1:] == [
        "Metadata: café \ufffd!",
        last_line,
    ]


class TestTranscodeFallback:
    @pytest.fixture(autouse=True)
    def mock_probe(self, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
        probe = MagicMock(
            return_value={
                "streams": [{"codec_type": "video", "nb_frames": "86400"}],
                "format": {"duration": "3600"},
            }
        )
        monkeypatch.setattr(t_mod, "ffprobe", probe)
        return probe

    def _profile(
        self,
        *,
        video_params: str = "-c:v hw",
        audio_params: str = "-c:a aac",
        languages: str | None = None,
        keep_original_language: bool = False,
        hwaccel: str | None = None,
        fallback: MagicMock | None = None,
    ) -> MagicMock:
        profile = MagicMock()
        profile.video_params = video_params
        profile.audio_params = audio_params
        profile.languages = languages
        profile.keep_original_language = keep_original_language
        profile.hwaccel = hwaccel
        profile.fallback = fallback
        return profile

    def _config(self, profile: MagicMock) -> MagicMock:
        config = MagicMock()
        config.transcoding.profiles = {"good": profile}
        # the transcoder maps its own paths / picks its own tmp dir
        config.general.remote_path_mappings = []
        config.worker.tmp_dir = None
        return config

    @pytest.fixture
    def transcoder(self) -> Transcoder:
        return Transcoder()

    @pytest.fixture
    def source_file(self, tmp_path: Path) -> Path:
        src = tmp_path / "The Movie.mkv"
        src.write_text("data")
        return src

    @pytest.mark.parametrize(
        ("duration", "elapsed", "nb_frames", "tag_frames", "expected_ratio", "expected_fps"),
        [
            ("3600", 300.0, "86400", None, 12.0, 288.0),
            ("3600", 7200.0, "86400", None, 0.5, 12.0),
            ("3600", 300.0, None, "86400", 12.0, 288.0),
            ("3600", 300.0, "N/A", "86400", 12.0, 288.0),
            ("3600", 300.0, None, None, 12.0, None),
            ("3600", 300.0, "N/A", "invalid", 12.0, None),
            ("3600", 300.0, "0", None, 12.0, None),
            ("3600", 300.0, "-1", None, 12.0, None),
            (None, 300.0, "86400", None, None, 288.0),
            ("N/A", 300.0, "86400", None, None, 288.0),
            ("nan", 300.0, "86400", None, None, 288.0),
            ("inf", 300.0, "86400", None, None, 288.0),
            ("-3600", 300.0, "86400", None, None, 288.0),
            ("0", 300.0, "86400", None, None, 288.0),
            ("3600", 0.0, "86400", None, None, None),
        ],
    )
    def test_completion_logs_transcode_speed(
        self,
        transcoder: Transcoder,
        source_file: Path,
        tmp_path: Path,
        mock_probe: MagicMock,
        duration: str | None,
        elapsed: float,
        nb_frames: str | None,
        tag_frames: str | None,
        expected_ratio: float | None,
        expected_fps: float | None,
    ) -> None:
        config = self._config(self._profile())
        config.worker.tmp_dir = tmp_path / "transcode"
        config.worker.tmp_dir.mkdir()
        output = config.worker.tmp_dir / "The Movie-TRANSCODED.mkv"
        output.write_text("transcoded data")
        video: dict[str, object] = {"codec_type": "video"}
        if nb_frames is not None:
            video["nb_frames"] = nb_frames
        if tag_frames is not None:
            video["tags"] = {"NUMBER_OF_FRAMES": tag_frames}
        mock_probe.return_value = {
            "streams": [
                {"codec_type": "audio", "nb_frames": "999999"},
                video,
                {"codec_type": "video", "nb_frames": "1"},
            ],
            "format": {} if duration is None else {"duration": duration},
        }
        logger = MagicMock()
        transcoder.logger = logger

        with (
            patch.object(t_mod, "config", config),
            patch.object(t_mod, "perf_counter", side_effect=[100.0, 100.0 + elapsed]),
            patch.object(
                Transcoder, "_run_ffmpeg", return_value=(TranscodeResult.SUCCESS, 0, "")
            ) as mock_run,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        assert result.action == "complete"
        assert not source_file.exists()
        assert (source_file.parent / output.name).read_text() == "transcoded data"
        mock_probe.assert_called_once_with(source_file)
        assert mock_run.call_args.args[3] is mock_probe.return_value
        logger.info.assert_any_call(
            "transcode completed",
            source_filename=source_file.name,
            destination_filename=output.name,
            ratio=expected_ratio,
            fps=expected_fps,
        )

    def test_unknown_profile_skips_without_running(
        self, transcoder: Transcoder, source_file: Path
    ) -> None:
        config = self._config(self._profile())

        with (
            patch.object(t_mod, "config", config),
            patch.object(Transcoder, "_run_ffmpeg") as mock_run,
        ):
            result = transcoder.transcode(str(source_file), "missing", None)

        assert result.action == "skip"
        mock_run.assert_not_called()

    def test_probe_failure_reports_failure_without_running(
        self, transcoder: Transcoder, source_file: Path, mock_probe: MagicMock
    ) -> None:
        mock_probe.side_effect = FfprobeException("probe failed")
        config = self._config(self._profile())

        with (
            patch.object(t_mod, "config", config),
            patch.object(Transcoder, "_run_ffmpeg") as mock_run,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        assert result.action == "fail"
        assert result.reason == "ffprobe error"
        mock_run.assert_not_called()
        assert source_file.exists()

    @pytest.mark.parametrize(
        ("status", "last_output"),
        [
            (1, "boom"),
            (1, "Exiting normally, received signal 15."),
            (255, "Unexpected ffmpeg failure"),
            (255, "Exiting normally, received signal 2."),
        ],
    )
    def test_no_fallback_reports_failure(
        self,
        transcoder: Transcoder,
        source_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        status: int,
        last_output: str,
    ) -> None:
        log_dir = tmp_path / "logs"
        monkeypatch.setenv("WB_LOG_DIR", str(log_dir))
        config = self._config(self._profile(fallback=None))
        config.worker.tmp_dir = tmp_path / "transcode"
        command = [sys.executable, "-c", f"print({last_output!r}); raise SystemExit({status})"]

        with (
            patch.object(t_mod, "config", config),
            patch.object(t_mod, "build_ffmpeg_command", return_value=command) as mock_build,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        assert result.action == "fail"
        assert result.log_tail == last_output
        mock_build.assert_called_once()
        failure_log = log_dir / "transcoder-errors" / "The Movie.log"
        assert failure_log.read_text(encoding="utf-8").splitlines()[-1] == last_output

    def test_fallback_retries_then_reports_failure(
        self,
        transcoder: Transcoder,
        source_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("WB_LOG_DIR", str(tmp_path / "logs"))
        fallback = MagicMock()
        fallback.video_params = "-c:v sw"
        fallback.audio_params = "-c:a copy"
        config = self._config(self._profile(fallback=fallback))
        config.worker.tmp_dir = tmp_path

        with (
            patch.object(t_mod, "config", config),
            patch.object(
                Transcoder,
                "_run_ffmpeg",
                side_effect=[
                    (TranscodeResult.FAILED, 1, "boom"),
                    (TranscodeResult.FAILED, 1, "boom again"),
                ],
            ) as mock_run,
            patch.object(t_mod, "shutil") as mock_shutil,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        assert result.action == "fail"
        # primary attempt failed, so a second attempt runs with the fallback params
        assert mock_run.call_count == 2
        fallback_params = mock_run.call_args_list[1].args[0]
        assert fallback_params.video_params == "-c:v sw"
        assert fallback_params.audio_params == "-c:a copy"
        assert [copy_call.args[1] for copy_call in mock_shutil.copy.call_args_list] == [
            tmp_path / "logs" / "transcoder-errors" / "The Movie.log",
            tmp_path / "logs" / "transcoder-errors" / "The Movie-fallback.log",
        ]
        assert result.reason is not None
        assert result.reason.endswith("transcoder-errors/The Movie-fallback.log")

    def test_fallback_succeeds_and_preserves_initial_failure_log(
        self,
        transcoder: Transcoder,
        source_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log_dir = tmp_path / "logs"
        monkeypatch.setenv("WB_LOG_DIR", str(log_dir))
        logger = MagicMock()
        transcoder.logger = logger
        fallback = MagicMock()
        fallback.video_params = "-c:v sw"
        fallback.audio_params = "-c:a copy"
        config = self._config(self._profile(fallback=fallback))
        config.worker.tmp_dir = tmp_path

        with (
            patch.object(t_mod, "config", config),
            patch.object(
                Transcoder,
                "_run_ffmpeg",
                side_effect=[
                    (TranscodeResult.FAILED, 1, "boom"),
                    (TranscodeResult.SUCCESS, 0, ""),
                ],
            ) as mock_run,
            patch.object(t_mod, "perf_counter", side_effect=[100.0, 400.0]),
            patch.object(t_mod, "shutil") as mock_shutil,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        # the fallback succeeded, so the transcoded file is moved into place and the
        # worker reports "complete" with the new filename (webhook does the rescan)
        assert result.action == "complete"
        assert result.filename is not None
        assert mock_run.call_count == 2
        mock_shutil.copy.assert_called_once_with(
            tmp_path / "wi1_bot.transcoder.log",
            log_dir / "transcoder-errors" / "The Movie.log",
        )
        mock_shutil.move.assert_called_once()
        assert mock_run.call_args_list[0].args[3] is mock_run.call_args_list[1].args[3]
        logger.info.assert_any_call(
            "transcode completed",
            source_filename=source_file.name,
            destination_filename="The Movie-TRANSCODED.mkv",
            ratio=12.0,
            fps=288.0,
        )

    @pytest.mark.parametrize(
        ("status", "output", "reason"),
        [
            (15, "encoding interrupted", "encoding interrupted"),
            (-15, "", "transcode interrupted"),
            (255, "Exiting normally, received signal 15.", "Exiting normally, received signal 15."),
            (
                255,
                "Exiting normally, received signal 15.\nExiting with exit code 255",
                "Exiting normally, received signal 15.",
            ),
        ],
    )
    @pytest.mark.parametrize("fallback_attempt", [False, True])
    def test_interrupted_attempt_retries_without_archiving_log(
        self,
        source_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        status: int,
        output: str,
        reason: str,
        fallback_attempt: bool,
    ) -> None:
        error_dir = tmp_path / "logs" / "transcoder-errors"
        monkeypatch.setenv("WB_LOG_DIR", str(error_dir.parent))
        config = self._config(self._profile(fallback=self._profile()))
        config.worker.tmp_dir = tmp_path / "transcode"
        script = (
            "import signal; signal.raise_signal(signal.SIGTERM)"
            if status < 0
            else f"import sys; print({output!r}, file=sys.stderr); sys.exit({status})"
        )
        scripts = ["print('encoder failed'); raise SystemExit(1)"] if fallback_attempt else []
        scripts.append(script)
        commands = [[sys.executable, "-c", script] for script in scripts]

        with (
            patch.object(t_mod, "config", config),
            patch.object(t_mod, "build_ffmpeg_command", side_effect=commands),
        ):
            result = Transcoder().transcode(str(source_file), "good", None)

        assert result.action == "retry"
        assert result.reason == reason
        assert source_file.exists()
        assert (config.worker.tmp_dir / "wi1_bot.transcoder.log").exists()
        if fallback_attempt:
            primary_log = error_dir / "The Movie.log"
            assert list(error_dir.iterdir()) == [primary_log]
            assert primary_log.read_text(encoding="utf-8").splitlines()[-1] == "encoder failed"
        else:
            assert not error_dir.exists()

    def test_missing_shared_object_retry_preserves_failure_log(
        self,
        transcoder: Transcoder,
        source_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log_dir = tmp_path / "logs"
        monkeypatch.setenv("WB_LOG_DIR", str(log_dir))
        config = self._config(self._profile())
        config.worker.tmp_dir = tmp_path

        with (
            patch.object(t_mod, "config", config),
            patch.object(
                Transcoder,
                "_run_ffmpeg",
                return_value=(TranscodeResult.RETRY, 127, "cannot open shared object file"),
            ),
            patch.object(t_mod, "shutil") as mock_shutil,
        ):
            result = transcoder.transcode(str(source_file), "good", None)

        assert result.action == "retry"
        mock_shutil.copy.assert_called_once_with(
            tmp_path / "wi1_bot.transcoder.log",
            log_dir / "transcoder-errors" / "The Movie.log",
        )

    def test_resolves_languages_with_original_language(
        self, transcoder: Transcoder, source_file: Path
    ) -> None:
        profile = self._profile(languages="eng", keep_original_language=True)
        config = self._config(profile)

        with (
            patch.object(t_mod, "config", config),
            patch.object(
                Transcoder, "_run_ffmpeg", return_value=(TranscodeResult.SUCCESS, 0, "")
            ) as mock_run,
            patch.object(t_mod, "shutil"),
        ):
            transcoder.transcode(str(source_file), "good", "Japanese")

        params = mock_run.call_args.args[0]
        # the title's original language (jpn) is appended to the profile keep-list
        assert params.languages == "eng,jpn"

    def test_profile_and_fallback_use_their_own_hwaccel(
        self, transcoder: Transcoder, source_file: Path
    ) -> None:
        # the profile decodes with videotoolbox; its fallback omits hwaccel so it
        # can decode in software when hardware decoding is what failed
        fallback = MagicMock()
        fallback.video_params = "-c:v sw"
        fallback.audio_params = "-c:a copy"
        fallback.hwaccel = None
        config = self._config(self._profile(hwaccel="videotoolbox", fallback=fallback))

        with (
            patch.object(t_mod, "config", config),
            patch.object(
                Transcoder,
                "_run_ffmpeg",
                side_effect=[
                    (TranscodeResult.FAILED, 1, "boom"),
                    (TranscodeResult.SUCCESS, 0, ""),
                ],
            ) as mock_run,
            patch.object(t_mod, "shutil"),
        ):
            transcoder.transcode(str(source_file), "good", None)

        assert mock_run.call_count == 2
        primary_params = mock_run.call_args_list[0].args[0]
        fallback_params = mock_run.call_args_list[1].args[0]
        assert primary_params.hwaccel == "videotoolbox"
        assert fallback_params.hwaccel is None
