"""Tests for inventory/storage.py (extension B).  OWNER: Person D

[ ] boundary: request exactly equal to free space -> fully granted
[ ] boundary: free space 0 -> every order becomes 0
[ ] request above free space -> total ordered == free space
[ ] the two rules give priority to different products
[ ] initial stock above capacity is rejected
[ ] with capacity on, total stock never exceeds capacity on any day
"""
