
#!/bin/bash

echo "Enter flyer image path:"
read -r file

if [ -f "$file" ]; then
    echo "Processing image..."

    if .venv/bin/python scanner.py "$file"; then
        echo "Event extracted successfully!"
        echo "Starting Google Calendar integration..."

        if .venv/bin/python calendar_integration.py output/events.json; then
            echo "Flyer processing and calendar integration completed!"
        else
            echo "Google Calendar integration failed."
            exit 1
        fi

    else
        echo "Event extraction failed."
        exit 1
    fi

else
    echo "File not found."
    exit 1
fi
