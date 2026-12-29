# =====================================================
# EduSummerizer YouTube Utilities
# backend/youtube.py
# =====================================================

from youtube_transcript_api import (
    YouTubeTranscriptApi,
    TranscriptsDisabled,
    NoTranscriptFound
)


# =====================================================
# VIDEO ID EXTRACTION
# =====================================================

def extract_video_id(url):
    """
    Extract the YouTube video ID from a URL.

    Supports:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID
    - https://www.youtube.com/shorts/VIDEO_ID
    - https://www.youtube.com/embed/VIDEO_ID

    Returns:
        str: The video ID, or None if not found.
    """
    if not url:
        return None

    url = url.strip()

    # watch?v=
    if "watch?v=" in url:
        return url.split("watch?v=")[1].split("&")[0]

    # youtu.be/
    if "youtu.be/" in url:
        return url.split("youtu.be/")[1].split("?")[0]

    # shorts/
    if "shorts/" in url:
        return url.split("shorts/")[1].split("?")[0]

    # embed/
    if "/embed/" in url:
        return url.split("/embed/")[1].split("?")[0]

    return None


def is_youtube_url(url):
    """
    Return True if the URL looks like a YouTube URL.
    """
    if not url:
        return False

    url = url.strip().lower()

    return (
        "youtube.com" in url
        or "youtu.be" in url
    )


# =====================================================
# TRANSCRIPT HELPERS
# =====================================================

def get_transcript(video_id, languages=None):
    """
    Fetch the transcript for a video.

    Args:
        video_id (str): The YouTube video ID.
        languages (list, optional): List of preferred language codes.

    Returns:
        list: A list of transcript entries
            [{"text": ..., "start": ..., "duration": ...}, ...]

    Raises:
        Exception: If the transcript is unavailable.
    """
    kwargs = {}
    if languages:
        kwargs["languages"] = languages

    try:
        transcript = YouTubeTranscriptApi.get_transcript(
            video_id,
            **kwargs
        )
        return transcript
    except TranscriptsDisabled:
        raise Exception(
            "Transcripts are disabled for this video."
        )
    except NoTranscriptFound:
        raise Exception(
            "No transcript found for this video."
        )
    except Exception as e:
        raise Exception(str(e))


def transcript_to_text(transcript):
    """
    Convert a transcript list into a single joined text string.
    """
    if not transcript:
        return ""

    return " ".join(
        item.get("text", "")
        for item in transcript
    )


def get_transcript_text(url):
    """
    High-level helper: extract transcript text from a YouTube URL.

    Args:
        url (str): The YouTube URL.

    Returns:
        str: The transcript text.

    Raises:
        Exception: On invalid URL or unavailable transcript.
    """
    video_id = extract_video_id(url)

    if not video_id:
        raise Exception("Invalid YouTube URL.")

    transcript = get_transcript(video_id)

    return transcript_to_text(transcript)


# =====================================================
# TRANSCRIPT LANGUAGES
# =====================================================

def list_transcript_languages(url):
    """
    List available transcript languages for a video.

    Args:
        url (str): The YouTube URL.

    Returns:
        list: [{"language": ..., "code": ..., "generated": ...}, ...]
    """
    video_id = extract_video_id(url)

    if not video_id:
        raise Exception("Invalid YouTube URL.")

    transcripts = YouTubeTranscriptApi.list_transcripts(video_id)

    languages = []

    for transcript in transcripts:
        languages.append({
            "language": transcript.language,
            "code": transcript.language_code,
            "generated": transcript.is_generated
        })

    return languages


# =====================================================
# END OF backend/youtube.py
# =====================================================
