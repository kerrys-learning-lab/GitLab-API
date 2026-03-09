from .note import Note

class Discussion:

    def __init__(self, gl_discussion, parent):
        self.gl_discussion = gl_discussion
        self.parent = parent
        self._notes = None

    @property
    def is_individual_note(self) -> bool:
        return self.gl_discussion.attributes.get('individual_note', True)

    @property
    def notes(self) -> list[Note]:
        if self._notes is None:
            self._notes = []

            note_data = self.gl_discussion.attributes.get('notes', [])
            for note in note_data:
                note = Note(note, self)
                self._notes.append(note)
        return self._notes
