class ClipPilotError(Exception):
    """Base domain error for ClipPilot."""


class JobNotFoundError(ClipPilotError):
    """Raised when a clip generation job cannot be found."""


class UploadNotFoundError(ClipPilotError):
    """Raised when an uploaded video cannot be resolved."""


class MediaToolError(ClipPilotError):
    """Raised when ffprobe/ffmpeg-like processing fails."""
