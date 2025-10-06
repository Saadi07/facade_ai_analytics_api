# Use an official Python runtime as a parent image
FROM python:3.10.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the current directory contents into the container at /app
COPY . .

# Install any needed packages specified in requirements.txt
RUN pip3 install -r requirements.txt

# Expose port 8000 to the outside world
EXPOSE 8000

# Run main.py when the container launches
CMD ["python3", "-u", "main.py"]
