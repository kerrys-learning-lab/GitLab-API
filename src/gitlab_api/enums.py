import enum

class EntityType(str, enum.Enum):
    Discussion = "Discussion"
    Group = "Group"
    Issue = "Issue"
    MergeRequest = "MergeRequest"
    Note = "Note"
    Pipeline = "Pipeline"
    Project = "Project"
    Reaction = "Reaction"
    User = "User"
