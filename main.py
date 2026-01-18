"""
Current project dependencies: Use uv for example.
requires-python = ">=3.10"
dependencies = [
    "aiohttp>=3.13.3",
    "nanoid>=2.0.0",
    "python-engineio==4.13.0",
    "python-socketio==5.8.0",
    "websocket-client>=1.9.0",
]
"""

from nanoid import generate
import json
import socketio
import asyncio
import subprocess


def copy2clip(txt):
    cmd = "echo " + txt.strip() + "|clip"
    return subprocess.check_call(cmd, shell=True)


def uuid():
    return generate(
        "0123456789abcdefghijklmnopqrstuvwxyz-_", 21
    )  # taken from the poinz repo, match their uuids


class PoinzClient(socketio.AsyncClient):
    """
    Websocket socket.io client for poinz.io.
    If no room is given, a new uuid is generated.

    onConnect:
    - joins a room with given username.

    onEvent:
    - listens for joinedRoom event to get the current user ID.
    - copies the room link to clipboard.
    - kicks any duplicate users with the same username.
    - adds self as spectator (no voting allowed).
    - adds a test story to the room.
    """

    def __init__(self, username="", room_id=None, **kwargs):
        super().__init__(**kwargs)
        self.user_id = ""
        self.room_id = room_id or uuid()
        self.username = username


client = PoinzClient(
    username="TPIEXT-bot",
    # room_id="95exxham5s6mj0wx78dy1",
    logger=False,
    engineio_logger=False,
)


@client.event
async def connect():
    await client.emit(
        "command",
        {
            "name": "joinRoom",
            "roomId": client.room_id,
            "payload": {"username": client.username},
            "id": uuid(),
        },
    )


@client.event
async def event(data):
    print("EVENT RECEIVED: ", json.dumps(data, sort_keys=True, indent=4))

    # only set user_id once at startup
    if data.get("name") == "joinedRoom" and not client.user_id:
        users = data.get("payload").get("users")
        for user in users:
            print(f"User: {user}")
            if (
                user.get("username") == client.username
                and user.get("id") == data.get("userId")
                or len(users) == 1  # first user to join has no username?
            ):
                client.user_id = user.get("id")
        print(f"User ID set to: {client.user_id}")

        copy2clip(f"https://poinz.io/{client.room_id}")

        for user in users:
            if (
                user.get("username") == client.username
                and not user.get("id") == client.user_id
            ):
                # Kick any extra users with my username (to avoid duplicates)
                print(f"Kicking duplicate user: {user}")
                await client.emit(
                    "command",
                    {
                        "name": "kick",
                        "roomId": client.room_id,
                        "userId": client.user_id,
                        "payload": {"userId": user.get("id")},
                        "id": uuid(),
                    },
                )

        # Set our user as spectator, no voting allowed
        await client.emit(
            "command",
            {
                "name": "toggleExclude",
                "roomId": client.room_id,
                "userId": client.user_id,
                "payload": {"userId": client.user_id},
                "id": uuid(),
            },
        )

        # Add a test story
        await client.emit(
            "command",
            {
                "name": "addStory",
                "roomId": client.room_id,
                "userId": client.user_id,
                "payload": {"title": "test"},
                "id": uuid(),
            },
        )


@client.event
async def disconnect():
    print("disconnected!")


async def main():
    await client.connect(
        "https://poinz.io/",
        transports=["websocket"],
        socketio_path="socket.io",
        headers={"Sec-WebSocket-Extensions": ""},
    )
    await client.wait()


if __name__ == "__main__":
    asyncio.run(main())
