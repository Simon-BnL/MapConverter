import base64
import json
import zlib
import os
import sys

# Function to convert block data from new format to old format
# New version: Byte 1&2: Id, Byte3: Damage, Byte 4&5: Vdata, Byte6: LData
# Old Version: Byte1: Id, Byte2: Damage, Byte3: Vdata, Byte4: LData
def convert_block_data(block_data):
    block_size = 6
    block_size_converted = 4  # After conversion, each block will have 4 bytes of data
    total_blocks = len(block_data) // block_size

    # Create a new bytearray for the converted data
    converted_data = bytearray(total_blocks * block_size_converted)
    for i in range(total_blocks):
        offset_original = i * block_size
        offset_converted = i * block_size_converted

        # Convert block ID. New version uses ushort (2 bytes) for block ID, old version uses byte.
        block_id = block_data[offset_original] + (block_data[offset_original + 1] << 8)
        if (block_id > 0xFF):
            print(f"Warning: Block ID {block_id} at index {i} exceeds 0xFF, which is not be supported in the old format. Converting to empty block.")
            converted_data[offset_converted] = 0x00
        else:
            converted_data[offset_converted] = block_data[offset_original]

        # No conversion needed for damage (second) byte. Both versions use a byte for damage. 
        # The bytes are in different positions because the ID uses 2 bytes in the new version.
        converted_data[offset_converted + 1] = block_data[offset_original + 2]

        # Convert vdata (shape/rotation/slope/) bytes. New version uses ushort (2 bytes), old version uses byte.
        vdata = block_data[offset_original + 3] + (block_data[offset_original + 4] << 8)
        if (vdata > 0xFF):
            print(f"Warning: VData {vdata} at index {i} exceeds 0xFF, which is not be supported in the old format. Converting to 0.")
            converted_data[offset_converted + 2] = 0x00
        else:
            converted_data[offset_converted + 2] = block_data[offset_original + 3]

        # Convert ldata (team/color) byte. 
        # New version uses byte, old version uses byte but in a different position.
        converted_data[offset_converted + 3] = block_data[offset_original + 5]
    
    return bytes(converted_data)

def decode_map_data(file_path):
    with open(file_path, 'r') as file:
        encoded_data = file.read().strip()
    
    # Add padding if needed
    if len(encoded_data) % 4 != 0:
        padding_needed = 4 - (len(encoded_data) % 4)
        encoded_data += '=' * padding_needed
    
    decoded_bytes = base64.b64decode(encoded_data)
    decoded_string = decoded_bytes.decode('latin-1')
    
    decoder = json.JSONDecoder()
    _, first_end = decoder.raw_decode(decoded_string, 0)

    map_data, _ = decoder.raw_decode(decoded_string, first_end)
    
    if 'blocks_data' in map_data and map_data['blocks_data']:
        blocks_base64 = map_data['blocks_data']
        blocks_compressed = base64.b64decode(blocks_base64)
        blocks_data_binary = zlib.decompress(blocks_compressed)
        map_data['blocks_data'] = convert_block_data(blocks_data_binary)
    
    if 'colors_data' in map_data and map_data['colors_data']:
        colors_base64 = map_data['colors_data']
        colors_compressed = base64.b64decode(colors_base64)
        colors_data_binary = zlib.decompress(colors_compressed)
        map_data['colors_data'] = colors_data_binary
    
    map_data["schema"] = 4
    map_data["version"] = 1
    return map_data

def save_map_data_to_bnlbin(map_data, custom_maps_path, map_name):
    # After having converted the block data, save back all the map_data to a new file, reversing the process of decoding done in decode_map_data
    if 'blocks_data' in map_data and isinstance(map_data['blocks_data'], bytes):
        blocks_data_binary = map_data['blocks_data']
        blocks_compressed = zlib.compress(blocks_data_binary)
        blocks_base64 = base64.b64encode(blocks_compressed).decode('latin-1')
        map_data['blocks_data'] = blocks_base64

    if 'colors_data' in map_data and isinstance(map_data['colors_data'], bytes):
        colors_data_binary = map_data['colors_data']
        colors_compressed = zlib.compress(colors_data_binary)
        colors_base64 = base64.b64encode(colors_compressed).decode('latin-1')
        map_data['colors_data'] = colors_base64

    # Wrap map_data in the outer JSON structure
    wrapper_object = {
        "name": map_name,
        "description": "",
        "default_image": True,
        "is_published": False,
        "map": map_data
    }

    json_string = json.dumps(wrapper_object, separators=(',', ':'))
    json_bytes = json_string.encode('latin-1')

    compressed_data = zlib.compress(json_bytes)

    output_file_name = map_name + '.bnlbin'
    output_path = os.path.join(custom_maps_path, output_file_name)
    
    with open(output_path, 'wb') as file:
        file.write(compressed_data)
    return output_path

def main(input_path, custom_maps_path, output_map_name):
    """
    Main function to convert map data.
    
    Args:
        input_path: Path to the input mapdata file or directory containing it
        custom_maps_path: Path to the CustomMaps directory
        output_map_name: Name for the output map 
    """
    # If input_path is a directory, look for 'mapdata' file inside it
    if os.path.isdir(input_path):
        input_file_path = os.path.join(input_path, 'mapdata')
        if not os.path.exists(input_file_path):
            print(f"Error: 'mapdata' file not found in directory '{input_path}'")
            sys.exit(1)
    else:
        input_file_path = input_path
        if not os.path.exists(input_file_path):
            print(f"Error: File '{input_file_path}' not found")
            sys.exit(1)

    
    # Process the map data
    map_data = decode_map_data(input_file_path)
    output_path = save_map_data_to_bnlbin(map_data, custom_maps_path, output_map_name)
    
    print(f"Successfully converted map from '{input_file_path}' to '{output_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python main.py <input_path> <custom_maps_path> <output_map_name>")
        print(r"Example: python main.py D:\SteamLibrary\steamapps\workshop\content\299360\2466328138\ D:\BlockNLoad\BlockNLoad-2016-11-03\UserData\CustomMaps\ sky_mania")
        sys.exit(1)
    
    input_path = sys.argv[1]
    custom_maps_path = sys.argv[2]
    output_map_name = sys.argv[3]
    
    main(input_path, custom_maps_path, output_map_name)