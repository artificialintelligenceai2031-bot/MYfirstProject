from pydantic import AwareDatetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Age = Literal["3-5", "6-8", "9-12", "13-17"]
Language = Annotated[str, Field(pattern=r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$", max_length=35)]
Label = Annotated[str, Field(min_length=1, max_length=120)]
Text = Annotated[str, Field(min_length=1, max_length=2000)]
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Grade = Annotated[int, Field(ge=1, le=12)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Model):
    nickname: str = Field(min_length=1, max_length=24, pattern=r"^[\p{L} '\-]+$")
    age_group: Age
    avatar: str = Field(min_length=1, max_length=50, pattern=r"^[^/:@.]+$")
    grade: Grade | None = None
    languages: list[Language] = Field(default=["en"], min_length=1, max_length=50)
    topics: list[Label] = Field(default=[], max_length=100)


class ScreenTime(Model):
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    source: str = Field(pattern=r"^[a-f0-9]{32}$")
    elapsed_ms: int = Field(strict=True, ge=0, le=90_000_000)


class Settings(Model):
    daily_minutes: int = Field(30, ge=0, le=1440)
    bedtime: Clock = "20:00"
    wake_time: Clock = "07:00"
    timezone: str = "UTC"
    comments: bool = False
    sharing: bool = False
    autoplay: bool = False
    blocked_creators: list[Label] = Field(default=[], max_length=1000)
    blocked_categories: list[Label] = Field(default=[], max_length=1000)

    @field_validator("timezone")
    @classmethod
    def zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown time zone")
        return value


class SettingsUpdate(Settings):
    profile_id: Label


class Config(Model):
    guest_limit: int = Field(5, ge=0)
    max_duration_seconds: int = Field(300, gt=0)
    max_upload_mb: int = Field(100, gt=0)
    daily_uploads: int = Field(20, ge=0)
    comments_enabled: bool = True
    sharing_enabled: bool = True
    maintenance: bool = False
    stop_publishing: bool = False
    automation_enabled: bool = False
    welcome: Literal["Little Videos. Big Wonders.", "Watch. Learn. Imagine.", "Ready to explore?", "Let's learn together!"] = "Little Videos. Big Wonders."
    theme: Literal["sky", "mint", "sunset"] = "sky"
    interface_language: Literal["en"] = "en"
    video_quality: Literal[360, 480, 720, 1080] = 720


class GuardianReview(Model):
    verified: bool = Field(strict=True)
    country: str | None = Field(None, pattern=r"^[A-Z]{2}$")
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def review_fields(self):
        if self.verified and (not self.country or not self.expires_at):
            raise ValueError("Country and expiry required")
        if not self.verified and (self.country or self.expires_at):
            raise ValueError("Revocation does not require verification details")
        return self


class Consent(Model):
    accepted: bool = Field(strict=True)
    version: str | None = Field(None, max_length=40)
    scope: str | None = Field(None, max_length=100)


class Reaction(Model):
    reaction: Literal["Loved It!", "So Funny!", "I Learned Something!", "Amazing!", "Now I Understand!", "Watch Again!"]


class Bookmark(Model):
    saved: bool


class Comment(Model):
    text: str = Field(min_length=1, max_length=200)


class Decision(Model):
    reason: str = Field("", max_length=500)


class VideoDecision(Decision):
    review_id: Label | None = None


class IncidentUpdate(Model):
    revision: int = Field(ge=0, strict=True)


class IncidentResolution(IncidentUpdate):
    outcome: Literal["CLEARED", "REMOVED"]
    confirmed: bool = Field(strict=True)


class Report(Model):
    reason: str = Field(min_length=1, max_length=500)
    urgent: bool = False


class Creator(Model):
    name: Label
    country: str = Field(pattern=r"^[A-Z]{2}$")
    policy: Literal[True]
    copyright: Literal[True]
    teacher: bool = False


class Upload(Model):
    filename: str = Field(max_length=255)
    size: int = Field(gt=0)


class Quiz(Model):
    question: Text
    options: list[Label] = Field(min_length=2, max_length=8)
    answer: int = Field(ge=0)
    explanation: Text

    @model_validator(mode="after")
    def check_answer(self):
        if self.answer >= len(self.options):
            raise ValueError("Invalid answer index")
        return self


class Metadata(Model):
    upload_id: Label
    thumbnail_id: Label | None = None
    subtitle_id: Label | None = None
    title: Label
    description: Text
    category: Label
    language: Language
    age_group: Age | Literal["all"]
    objective: Text
    ai_tool: Text
    script_source: Text
    music_rights: Text
    voice_rights: Text
    evidence: Text
    copyright: Literal[True]
    ai_generated: Literal[True]
    grade: Grade | None = None
    subject: str = Field("", max_length=120)
    chapter: str = Field("", max_length=120)
    curriculum: str = Field("", max_length=120)
    difficulty: str = Field("", max_length=120)
    sources: str = Field("", max_length=2000)
    quiz: Quiz | None = None


class Catalog(Model):
    name: Label
    active: bool = Field(True, strict=True)
    guest_enabled: bool = Field(False, strict=True)
    creator_enabled: bool = Field(False, strict=True)


class Schedule(Model):
    review_id: Label
    scheduled_at: AwareDatetime


class Job(Model):
    topic: Label
    age_group: Age | Literal["all"]
    language: Language
    objective: Text
    kind: Label


class JobStatus(Model):
    status: Literal["GENERATING", "SUBMITTED", "FAILED"]
    video_id: Label | None = None
    error: str | None = Field(None, max_length=500)
