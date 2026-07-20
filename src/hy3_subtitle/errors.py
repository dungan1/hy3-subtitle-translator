from __future__ import annotations


class SubtitleTranslatorError(Exception):
    """Base class for user-facing application failures."""

    exit_code = 1


class ConfigurationError(SubtitleTranslatorError):
    exit_code = 2


class InputFileError(SubtitleTranslatorError):
    exit_code = 3


class SrtParseError(SubtitleTranslatorError):
    exit_code = 4


class ProviderConfigurationError(SubtitleTranslatorError):
    exit_code = 5


class ProviderError(SubtitleTranslatorError):
    exit_code = 6

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class ResponseValidationError(SubtitleTranslatorError):
    exit_code = 7


class OutputFileError(SubtitleTranslatorError):
    exit_code = 8

