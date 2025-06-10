# lambda_function.py
import json
import main  # Import your main script assuming run_event_pipeline is there

# Or import the function directly if it's defined elsewhere:
# from main import run_event_pipeline

print("Lambda function initializing...")  # Logs on cold start


def lambda_handler(event, context):
    """
    AWS Lambda handler function triggered by EventBridge schedule.
    Runs the full Pokemon Go event pipeline.
    """
    print(
        "Lambda handler started. Event received:", json.dumps(event, indent=2)
    )  # Log trigger event

    try:
        # Call your main pipeline function.
        final_event_list = main.run_event_pipeline()

        if final_event_list == "Abort":
            print(f"Pipeline finished. Aborted.")
            return {
                "statusCode": 200,
                "body": json.dumps(f"Pipeline executed successfully, but aborted."),
            }

        print(f"Pipeline finished. Processed/Wrote {len(final_event_list)} events.")
        return {
            "statusCode": 200,
            "body": json.dumps(
                f"Pipeline executed successfully. Final event count: {len(final_event_list)}"
            ),
        }
    except Exception as e:
        print(f"ERROR running event pipeline: {e}")
        # import traceback # Uncomment for detailed stack trace in CloudWatch
        # print(traceback.format_exc()) # Uncomment for detailed stack trace
        # Raise the exception to signal failure to Lambda/EventBridge
        raise e


if __name__ == "__main__":
    print("Testing handler locally...")
    test_event = {}  # Simulate EventBridge event
    test_context = None
    lambda_handler(test_event, test_context)
    print("Local test finished.")
