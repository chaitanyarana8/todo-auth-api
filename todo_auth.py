from flask import Flask,request,jsonify
import sqlite3
from datetime import datetime
import hashlib

app = Flask(__name__)
DATABASE = ("todo_auth.db")

# helper  function to check  if user  is authenticated
def get_current_user():
    '''Check token and return user_id , or None if invaild'''
    token = request.headers.get('Authorization')

    if not token:
        return None
    
    try: 
        # Our simple token is  just the user_id
        user_id = int(token)

        # verifiy user exists in database
        conn = sqlite3.connect(DATABASE) 
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE id = ?',(user_id,)
                       )
        user = cursor.fetchone()
        conn.close()

        if user:
            return user_id # return user_id if vaild
        else:
            return None  # return  user don't exists
    except (ValueError,TypeError):
        return None # invaild for token format

# Create database and table
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Users table
    cursor.execute('''CREATE TABLE IF NOT EXISTS users(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   username TEXT UNIQUE NOT NULL,
                   password TEXT NOT NULL,
                   email TEXT,
                   created_at TEXT
                   )
''')
    
    # Tools table
    cursor.execute('''
CREATE TABLE IF NOT EXISTS todos (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   user_id INTEGER NOT NULL,
                   task TEXT NOT NULL,
                   status TEXT DEFAULT 'pending',
                   created_at TEXT)

''')
    conn.commit()
    conn.close()
    print('Database Created.')
init_db()

# home route
@app.route('/')
def home():
    return jsonify({
        'message': "Todo API With Authentication.",
        'endpoints' :{
            'POST /register': 'Register New User',
            'POST /login': 'Login user',
            'GET /todos' : "Get my todos",
            'POST /todos': 'Add new todo'
        }
    }
    )

@app.route('/register', methods = ['POST'])
def register():
    # json data base it like traslater
    data = request.get_json()

    # Validate  data
    if not data or 'username' not in data or 'password' not in  data:
        return jsonify({
            'success': False,
            'message': 'Username and Password Required'
        }),400  # 400 for  Bad Request
    
    username = data['username'].strip()
    password = data['password'].strip()
    email = data.get('email','').strip()

    # Validate user length
    if len(username) <3:
        return jsonify ({
            'success': False,
            'message': 'Username  must  be at least 3 characters'
        }),400 # bad request for 400
    
    # Validate password length
    if len(password) < 3:
        return jsonify ({
            'success': False,
            'message': 'Password must be at least 3 characters'
        }),400 #  bad request for 400 
    
    # hash password for security
    hash_password =  hashlib.sha256(password.encode()).hexdigest()

    # check if username  already  exists
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?',(username,))
    existing = cursor.fetchone()

    if existing:
         conn.close()
         return jsonify({
             'success': False,
             'message': 'Username already exists'
         }),400 # bad request for 400
    
    # insert new user
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('INSERT INTO users (username,password,email,created_at) VALUES (?,?,?,?)',(username,hash_password,email,created_at))

    conn.commit()
    user_id = cursor.lastrowid
    conn.close()

    return jsonify({
        'success': True,
        'message': 'User registered successfully',
        'user': {
            'id': user_id,
            'username': username,
            'email': email
        }
    }),201 # 201 for created


# user login
@app.route('/login', methods = ['POST'])
def login():
    data = request.get_json()

    # validate data
    if not data or 'username' not in data or 'password' not in data:
        return jsonify ({
            'success': False,
            'message': 'Username and password required'
        }), 400 # bad request
    
    username = data['username'].strip()
    password = data['password'].strip()

    # hash the input  password  to compare
    hash_password  = hashlib.sha256(password.encode()).hexdigest()

    # check if user  exists  with  this  username and password
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ? AND password = ? ',(username,hash_password)
                   )
    user = cursor.fetchone()
    conn.close()

    # if user is not found and password is wrong
    if not user:
        return jsonify ({
            'success': False,
            'message': 'Invaild username and password'
        }),401 # unauthorized 
    
    # login    successful - return token
    # for now,  we'll  use user_id as simple token
    token = str(user[0]) # user[0] is the id

    return jsonify ({
        'success' : True,
        'message': 'Login  successful',
        'token': token,
        'user': {
            'id' : user[0],
            'username': user[1],
            'email': user[3]
        }
    }),200 # ok


# Add  new todo (requires  login)
@app.route('/todos', methods = ['POST'])
def add_todo():
    # check the user is login
    user_id = get_current_user()

    if not user_id:
        return jsonify ({
            'success': False,
            'message': 'Authentication required. Please  login  first.'
        }),401 # 401= unauthorized 

    # get  todo data
    data = request.get_json()

    if not data or 'task' not in data:
        return jsonify ({
            'success': False,
            'message': 'Task is required.'
        }),400 # bad request

    task = data['task'].strip()

    if len(task)<3:
        return jsonify ({
            'success': False,
            'message': 'Task must be at least  3  Characters.'
        }),400 # bad request

    # add todo task  to database
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('INSERT INTO todos (user_id,task,status,created_at) VALUES (?,?,?,?)',(user_id,task,'pending',created_at)
                    )
    conn.commit()
    todo_id = cursor.lastrowid
    conn.close()

    return jsonify ({
        'success': True,
        'message': 'Todo  added  Successfully',
        'todo': {
            'id': todo_id,
            'task': task,
            'status': 'pending',
            'created_at': created_at
        }
    }),201 # 201 = ok

# Get all my todos (requires login)
@app.route('/todos', methods = ['GET'])
def get_todos():
    # check if user is login 
    user_id =  get_current_user()

    if not user_id:
        return jsonify ({
            'success': False,
            'message': 'Authentication required. Please  login first.'
        }),401 # unauthorized = 401
    

    # Get only  this user's  todos
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM todos WHERE user_id = ? ORDER BY created_at DESC',(user_id,)
                   )
    todos = cursor.fetchall()
    conn.close()

    # format  todos
    todo_list = []
    for todo in todos:
        todo_list.append({
            'id': todo[0],
            'task': todo[2],
            'status': todo[3],
            'created_at': todo[4]
        })
    # ADD THIS RETURN STATEMENT!
    return jsonify({
        'success': True,
        'count': len(todo_list),
        'todos': todo_list
    }), 200

# Update todo (requires login, only own  todos)
@app.route('/todos/<int:id>', methods = ['PUT'])
def update_todo(id):
    # Check  if user  is logged in 
    user_id = get_current_user()

    if not user_id:
        return jsonify({
            'success': False,
            'message': 'Authentication  required. Please login first'
        }),401
    
    # Check if todo exists  and belongs to this  user
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM todos WHERE id = ? AND user_id =?',(id,user_id))

    todo = cursor.fetchone()

    if not todo:
        return jsonify ({
            'success': False,
            'message': 'Todo not found  or you  do not have permission'
        }),404 # Not found = 404
    # Get update data
    data = request.get_json()

    if not data:
        return jsonify({
            'success': False,
            'message': 'No data provided'
        }),400 # bad request
    # update task and/ or  status
    new_task = data.get('task',todo[2]).strip() # todo[2] current task
    new_status = data.get('status',todo[3]) # todo[3]current status

    # validate status
    if new_status not in ['pending','completed']:
        conn.close()
        return jsonify({
            'success': False,
            'message': 'Status must be "pending" or "completed"'
        }),400 # bad request
    # validate task length
    if len(new_task)<3:
        conn.close()
        return jsonify({
            'success': False,
            'message': 'Task must be at least 3 Characters'
        }),400 # bad request
    
    # udpate todo
    cursor.execute('UPDATE todos SET task = ?, status = ? WHERE id =?',(new_task,new_status,id))
    conn.commit()
    conn.close()

    return jsonify ({
        'success': True,
        'message': 'Todo updated successfully',
        'todo': {
            'id': id,
            'task' : new_task,
            'status': new_status
        }
    }),200 # ok


# Delete todo (requires  login, only own todos)
@app.route('/todos/<int:id>',methods = ['DELETE'])
def delete_todo(id):
    # Check  if user  is logged in 
    user_id = get_current_user()

    if not user_id:
        return jsonify({
            'success': False,
            'message': 'Authentication required.  Please login first'
        
        }),401 # unauthoized
    
    # Check the  todo exists  and belogs  to  this user
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM todos WHERE id =? AND user_id =?',(id,user_id))
    todo = cursor.fetchone()

    if not todo:

        return jsonify({
            'success': False,
            'message': 'Todo not found or you do not have permission'
        }),404 # not found
    
    # Delete todo
    cursor.execute('DELETE FROM todos WHERE id = ?',(id,))
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'message': 'Todo deleted successfully'
    }),200 # ok

if __name__ == "__main__":
    import os
    port = int(os.environ.get('PORT',5002))
    app.run(host='0.0.0.0',port=port,debug=False)

    