import os
import urllib.request

def download_video():
    url = "https://github.com/intel-iot-devkit/sample-videos/raw/master/car-detection.mp4"
    output_path = "data/traffic.mp4"
    
    if not os.path.exists("data"):
        os.makedirs("data")

    if not os.path.exists(output_path):
        print(f"Downloading sample video to {output_path}...")
        try:
            urllib.request.urlretrieve(url, output_path)
            print("Download complete.")
        except Exception as e:
            print(f"Error downloading: {e}")
    else:
        print(f"File {output_path} already exists.")

if __name__ == "__main__":
    download_video()
