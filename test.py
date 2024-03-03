import queue
import threading
import time
import random

def producer(q):
    for _ in range(10):
        # Simulate producing a string every few minutes
        sleep_time = random.randint(1,5)
        time.sleep(sleep_time)  # sleep for 2 seconds for demonstration
        q.put(f"Produced string after {sleep_time} seconds")

def consumer(q):
    # while True:
    # Block until a string is available
    string = q.get()
    print(f"Processing: {string}")
    q.task_done()

# Create a FIFO queue
q = queue.Queue()

# Create and start the producer and consumer threads
producer_thread = threading.Thread(target=producer, args=(q,))
consumer_thread = threading.Thread(target=consumer, args=(q,))

producer_thread.start()
consumer_thread.start()

# Wait for both threads to finish
producer_thread.join()
consumer_thread.join()
