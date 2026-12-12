
import { useState, useEffect } from 'react'
import './App.css'

function App() {
  const [activeTab, setActiveTab] = useState('All Files')
  const [isLoggedIn, setIsLoggedIn] = useState(false)
const [email, setEmail] = useState('')
const [password, setPassword] = useState('')
const [loginError, setLoginError] = useState('')
  const [files, setFiles] = useState([])
  const [previewFile, setPreviewFile] = useState(null)
  const [trashedFiles, setTrashedFiles] = useState([])
  const [starredFiles, setStarredFiles] = useState(() => {
  return JSON.parse(localStorage.getItem('cloudvault_starred')) || []
})
useEffect(() => {
  localStorage.setItem(
    'cloudvault_starred',
    JSON.stringify(starredFiles)
  )
}, [starredFiles])
  const [searchQuery, setSearchQuery] = useState('')
  const [sortOrder, setSortOrder] = useState('newest')
  const [totalStorage, setTotalStorage] = useState(0)
const [error, setError] = useState('')
const [uploadMessage, setUploadMessage] = useState('')
const [uploading, setUploading] = useState(false)
const [loginCelebrating, setLoginCelebrating] = useState(false)
const handleUpload = async (e) => {
  const file = e.target.files[0]
  if (!file) return

  setUploading(true)
  setUploadMessage('')
  setError('')

  const formData = new FormData()
  formData.append('file', file)

  try {
    const response = await fetch('http://localhost:5000/upload', {
      method: 'POST',
      credentials: 'include',
      body: formData,
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Upload failed')
    }

    setUploadMessage('File uploaded successfully!')

    const filesResponse = await fetch('http://localhost:5000/files', {
      credentials: 'include',
    })

    const filesData = await filesResponse.json()
setFiles(filesData.files || [])
setTotalStorage(filesData.total_storage || 0)
  } catch (err) {
    setError(err.message)
  } finally {
    setUploading(false)
    e.target.value = ''
  }
}

useEffect(() => {
  if (!isLoggedIn) return
  if (activeTab === 'Trash') {
  loadTrash()
}

  fetch('http://localhost:5000/files', {
    credentials: 'include',
  })
    .then((response) => {
      if (!response.ok) {
        throw new Error('Could not load files')
      }
      return response.json()
    })
    .then((data) => {
  setFiles(data.files || [])
  setTotalStorage(data.total_storage || 0)
})
    .catch((err) => {
      setError(err.message)
    })
}, [isLoggedIn, activeTab])
const loadTrash = async () => {
  try {
    const response = await fetch('http://localhost:5000/trash', {
      credentials: 'include',
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Could not load Trash')
    }

    setTrashedFiles(data.files || [])
  } catch (err) {
    setError(err.message)
  }
}
const handlePermanentDelete = async (fileId) => {
  const confirmed = window.confirm(
    'Permanently delete this file? This cannot be undone.'
  )

  if (!confirmed) return

  try {
    const response = await fetch(
      `http://localhost:5000/permanent-delete/${fileId}`,
      {
        method: 'DELETE',
        credentials: 'include',
      }
    )

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Could not permanently delete file')
    }

    await loadTrash()

  } catch (err) {
    setError(err.message)
  }
}
const handleRestore = async (fileId) => {
  try {
    const response = await fetch(
      `http://localhost:5000/restore/${fileId}`,
      {
        method: 'POST',
        credentials: 'include',
      }
    )

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Could not restore file')
    }

    await loadTrash()

    const filesResponse = await fetch('http://localhost:5000/files', {
      credentials: 'include',
    })

    const filesData = await filesResponse.json()
    setFiles(filesData.files || [])
    setTotalStorage(filesData.total_storage || 0)

  } catch (err) {
    setError(err.message)
  }
}
const handleDelete = async (fileId) => {
  const confirmed = window.confirm('Are you sure you want to delete this file?')

  if (!confirmed) return

  try {
    const response = await fetch(`http://localhost:5000/delete/${fileId}`, {
      method: 'DELETE',
      credentials: 'include',
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Could not delete file')
    }

    const filesResponse = await fetch('http://localhost:5000/files', {
  credentials: 'include',
})

const filesData = await filesResponse.json()

setFiles(filesData.files || [])
setTotalStorage(filesData.total_storage || 0)
  } catch (err) {
    setError(err.message)
  }
}
const handleLogin = async (e) => {
  e.preventDefault()
  setLoginError('')

  try {
    const response = await fetch('http://localhost:5000/login', {
      method: 'POST',
  
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify({ email, password }),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Login failed')
    }
setLoginCelebrating(true)
setPassword('')

setTimeout(() => {
  setLoginCelebrating(false)
  setIsLoggedIn(true)
}, 2500)
    
  } catch (error) {
    setLoginError(error.message)
  }
}
  if (!isLoggedIn) {
  return (
    <div className="login-container">
      <form className="login-card" onSubmit={handleLogin}>
        <div className={`robot ${password ? 'robot-shy' : ''} ${loginCelebrating ? 'robot-celebrating' : ''}`}>
  <div className="robot-antenna"></div>
  <div className="robot-head">
    <div className="robot-eyes">
      <span></span>
      <span></span>
    </div>
    <div className="robot-mouth"></div>
  </div>
  <p>VAULT BOT</p>
</div>
        <h1>☁ CloudVault</h1>
        <p>Your personal cloud storage</p>

        <h2>Welcome Back</h2>

        <input
          type="email"
          placeholder="Email address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {loginError && <p className="error">{loginError}</p>}

        <button type="submit">Login</button>
      </form>
    </div>
  )
}

return (
  <div className="app">
      <aside className="sidebar">
        <h2 className="logo">☁ CloudVault</h2>

        <input
  type="file"
  id="file-upload"
  style={{ display: 'none' }}
  onChange={handleUpload}
/>

<button
  className="upload-btn"
  onClick={() => document.getElementById('file-upload').click()}
  disabled={uploading}
>
  {uploading ? 'Uploading...' : '+ Upload Files'}
</button>

        <p className="menu-title">WORKSPACE</p>

        {['All Files', 'Recent', 'Starred', 'Trash'].map((item) => (
          <button
            key={item}
            className={`menu-item ${activeTab === item ? 'active' : ''}`}
            onClick={() => setActiveTab(item)}
          >
            {item}
          </button>
        ))}

        <div className="storage">
  <p>Storage</p>

  <div className="storage-bar">
    <div
      style={{
        width: `${Math.min((totalStorage / (15 * 1024 ** 3)) * 100, 100)}%`
      }}
    />
  </div>

  <small>
    {(totalStorage / (1024 ** 3)).toFixed(4)} GB of 15 GB used
  </small>
</div>
      </aside>

      <main className="main">
        <header className="topbar">
  <h2>{activeTab}</h2>

  <input
    type="text"
    className="search-input"
    placeholder="Search your files..."
    value={searchQuery}
    onChange={(e) => setSearchQuery(e.target.value)}
  />
  <select
  className="search-input"
  value={sortOrder}
  onChange={(e) => setSortOrder(e.target.value)}
>
  <option value="newest">Newest First</option>
  <option value="oldest">Oldest First</option>
  <option value="az">Name A–Z</option>
  <option value="za">Name Z–A</option>
</select>

  <div className="profile">K</div>
</header>

        <section className="welcome">
          <h1>Welcome to CloudVault 👋</h1>
          <p>Your personal cloud storage, all in one place.</p>
        </section>

        <section className="stats">
  <div className="stat-card">
    <span>Total Files</span>
    <h2>{files.length}</h2>
  </div>

  <div className="stat-card">
    <span>Storage Used</span>
    <h2>{(totalStorage / (1024 ** 3)).toFixed(4)} GB</h2>
  </div>

  <div className="stat-card">
    <span>Available Space</span>
    <h2>{Math.max(15 - totalStorage / (1024 ** 3), 0).toFixed(2)} GB</h2>
  </div>
</section>

        <section className="files-section">
          <h2>{activeTab === 'Trash' ? 'Trash' : 'Your Files'}</h2>
          {error && <p className="error">{error}</p>}
          {activeTab === 'Trash' && (
  <div className="file-list">
    {trashedFiles.length === 0 ? (
      <div className="empty-state">
        <div className="empty-icon">🗑️</div>
        <h3>Trash is empty</h3>
        <p>Files you delete will appear here.</p>
      </div>
    ) : (
      trashedFiles.map((file) => (
        <div className="file-item" key={file.id}>
          <div className="file-details">
            <span className="file-name">🗑️ {file.filename}</span>
            <small>
              {new Date(file.upload_date).toLocaleDateString()}
            </small>
          </div>
          <div className="file-actions">
  <button
    className="restore-btn"
    onClick={() => handleRestore(file.id)}
  >
    Restore
  </button>

  <button
    className="delete-btn"
    onClick={() => handlePermanentDelete(file.id)}
  >
    Delete Permanently
  </button>
</div>
        </div>
      ))
    )}
  </div>
)}

{files.filter((file) =>
  file.filename.toLowerCase().includes(searchQuery.toLowerCase())
).length === 0 ? (
  <div className="empty-state">
    <div className="empty-icon">☁</div>
   <h3>
  {searchQuery ? 'No matching files found' : 'No files yet'}
</h3>

<p>
  {searchQuery
    ? 'Try searching with a different filename.'
    : 'Your uploaded files will appear here.'}
</p>
  </div>
) : (
  <div className="file-list">
    {files
      .filter((file) =>
  file.filename.toLowerCase().includes(searchQuery.toLowerCase()) &&
  (activeTab !== 'Starred' || starredFiles.includes(file.id)) &&
  (activeTab !== 'Recent' ||
    new Date(file.upload_date) >=
    new Date(Date.now() - 7 * 24 * 60 * 60 * 1000))
)
      .sort((a, b) => {
        if (sortOrder === 'newest')
          return new Date(b.upload_date) - new Date(a.upload_date);
        if (sortOrder === 'oldest')
          return new Date(a.upload_date) - new Date(b.upload_date);
        if (sortOrder === 'az')
          return a.filename.localeCompare(b.filename);
        if (sortOrder === 'za')
          return b.filename.localeCompare(a.filename);
        return 0;
      })
      .map((file) => (
        <div className="file-item" key={file.id}>
          <div className="file-details">
            <span className="file-name">
              <span className="file-icon">
                {file.filename.toLowerCase().endsWith('.pdf') ? '📕' :
                 /\.(jpg|jpeg|png|gif|webp)$/i.test(file.filename) ? '🖼️' :
                 /\.(doc|docx)$/i.test(file.filename) ? '📝' :
                 /\.(zip|rar|7z)$/i.test(file.filename) ? '📦' :
                 /\.(mp4|mkv|mov)$/i.test(file.filename) ? '🎬' :
                 '📄'}
              </span>
              {file.filename}
            </span>
            <small>
              {(file.size / 1024).toFixed(2)} KB ·{' '}
              {new Date(file.upload_date).toLocaleDateString()}
            </small>
          </div>
          <div className="file-actions">
  <button
    className="star-btn"
    onClick={() =>
      setStarredFiles((prev) =>
        prev.includes(file.id)
          ? prev.filter((id) => id !== file.id)
          : [...prev, file.id]
      )
    }
  >
    {starredFiles.includes(file.id) ? '⭐' : '☆'}
  </button>

  <button
    className="delete-btn"
    onClick={() => handleDelete(file.id)}
  >
    Delete
  </button>

  <button
    className="preview-btn"
    onClick={() => setPreviewFile(file)}
  >
    Preview
  </button>

  <a
    className="download-btn"
    href={`http://localhost:5000/download/${file.id}`}
  >
    Download
  </a>
</div>
        </div>
      ))}
  </div>
)}
        </section>
      </main>
      {previewFile && (
  <div className="preview-overlay">
    <div className="preview-modal">
      <div className="preview-header">
        <h3>{previewFile.filename}</h3>
        <button onClick={() => setPreviewFile(null)}>
          ✕
        </button>
      </div>

      {previewFile.filename.toLowerCase().endsWith('.pdf') ? (
        <iframe
          src={`http://localhost:5000/preview/${previewFile.id}`}
          title="PDF Preview"
          className="preview-content"
        />
      ) : /\.(jpg|jpeg|png|gif|webp)$/i.test(previewFile.filename) ? (
        <img
          src={`http://localhost:5000/preview/${previewFile.id}`}
          alt={previewFile.filename}
          className="preview-content"
        />
      ) : previewFile.filename.toLowerCase().endsWith('.txt') ? (
        <iframe
          src={`http://localhost:5000/preview/${previewFile.id}`}
          title="Text Preview"
          className="preview-content"
        />
      ) : (
        <p>Preview is not available for this file type.</p>
      )}
    </div>
  </div>
)}
    </div>
  )
}

export default App
