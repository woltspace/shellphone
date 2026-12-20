"""Apply only in the disposable manager065 build tree."""
from pathlib import Path
from shutil import copyfile
root=Path(__file__).parent
copyfile(root/"hosted_rooms.py","container/lib/hosted_rooms.py")
copyfile(root.parents[1]/"web/src/People.tsx","lodge/src/People.tsx")
copyfile(root/"HostedRooms.tsx","lodge/src/HostedRooms.tsx")
for file,marker,addition in [
    ("container/connectors/phone/phone_connector.py",'        if url.path == "/api/shellphones/manage"', '''        if url.path == "/api/shellphones/hosted" and isinstance(data,dict):
            import hosted_rooms
            return self.answer(*hosted_rooms.manage(data))
'''),
    ("lodge/src/RoomManager.tsx",'import { roomCabin','import { HostedRooms } from "./HostedRooms";\n'),
    ("lodge/src/RoomManager.tsx",'        <Section title={`Rooms','        <HostedRooms />\n')]:
    path=Path(file)
    text=path.read_text()
    assert marker in text and addition not in text
    path.write_text(text.replace(marker,addition+marker,1))
