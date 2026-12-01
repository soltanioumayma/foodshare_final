import logging
import socket
import threading

from server.request_handler import handle_client, worker

HOST = "127.0.0.1"
PORT = 5000

NUMBER_OF_WORKERS = 3

log = logging.getLogger("foodshare")


def configurer_logs():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(threadName)s] %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("foodshare.log", encoding="utf-8"),
        ],
    )


def start_server():

    server = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    server.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    server.bind((HOST, PORT))
    server.listen()

    print("================================")
    print("       FOODSHARE SERVER")
    print("================================")

    # threads
    for i in range(NUMBER_OF_WORKERS):

        thread = threading.Thread(
            target=worker,
            name=f"worker-{i + 1}",
            daemon=True
        )

        thread.start()

        log.info("Worker %d demarre.", i + 1)

    log.info("Serveur en attente sur %s:%s", HOST, PORT)

    try:

        while True:

            client_socket, address = server.accept()

            thread = threading.Thread(
                target=handle_client,
                args=(client_socket, address),
                daemon=True
            )

            thread.start()

    except KeyboardInterrupt:
        log.info("Arret du serveur.")

    finally:
        server.close()


if __name__ == "__main__":
    configurer_logs()
    start_server()
