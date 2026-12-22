def binary_search(arr, target):
    """
    Search for a target value within a sorted array.
    Returns the index if found, or -1 otherwise.
    """
    left = 0
    right = len(arr) - 1

    while left <= right:
        mid = (left + right) // 2
        guess = arr[mid]

        if guess == target:
            return mid
        elif guess < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1


if __name__ == "__main__":
    numbers = [2, 4, 7, 10, 15, 23, 38, 45]
    print("Found target 15 at index:", binary_search(numbers, 15))
